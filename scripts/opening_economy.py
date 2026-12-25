"""Inputs shared by the opening history writer and the on-disk economic audit."""
from collections import defaultdict
import csv
from fractions import Fraction
import json
from pathlib import Path
import re
from typing import NamedTuple

from opening_politics import CLINICS
from opening_spec import LAW_TECH_EXCEPTIONS
from opening_world import RESOURCES, layered_files, read
from pdx_script import ROOT, entries, mapping, merged, parse, parse_text

TRADE = "building_trade_center"
TRADE_PM = '"pm_trade_center_trade_quantity_normal"'
SUPPLY = "building_modern_state_baseline"
SUPPLY_PM = "pm_prewar_base"
LOG = "building_logging_camp"
FISH = "building_fishing_wharf"
WATER = "building_water_plant"
SHIPYARD = "building_shipyard"
MARINE = {FISH, "building_whaling_station"}
EXTRACTION = {*RESOURCES, *MARINE, WATER, "building_copper_mine",
              "building_commonores_mine", "building_sulfur_mine", "building_lead_mine",
              "building_bauxite_mine", "building_oil_rig"}
FARMS = {"building_wheat_farm", "building_rye_farm", "building_millet_farm",
         "building_rice_farm", "building_cotton_plantation", "building_livestock_ranch"}
INDUSTRY = {SHIPYARD, "building_tooling_workshop", "building_textile_mill", "building_food_industry",
            "building_steel_mill", "building_motor_industry", "building_alloys_plant",
            "building_chemical_plant", "building_explosives_factory", "building_glassworks"}
ALASKA = ("STATE_ALASKA", "WAK")
COUNTRY_HISTORY = Path("common/history/countries/zzzz_ffpa_new_countries.txt")
COMPENSATION = "zzzz_ffpa_alaska_compensation.txt"
SCALE = 100_000  # Victoria 3 CFixedPoint


class Production(NamedTuple):
    before: int
    add: int
    methods: tuple
    purpose: str


def production_plan():
    """One change per holding and building, applied after the four-resource allocation."""
    plan = defaultdict(dict)
    with (ROOT / "scripts/opening_production.tsv").open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            plot = row["state"], row["tag"]
            name = row["building"]
            item = Production(int(row["before"]), int(row["add"]), tuple(row["methods"].split()), row["purpose"])
            assert name in EXTRACTION | FARMS | INDUSTRY and name not in plan[plot], (plot, name)
            assert item.methods and item.before >= 0 and item.add >= 0 and item.before + item.add > 0, row
            assert item.purpose in {"opening", "upgrade", "retune"}, row
            assert (item.add == 0) == (item.purpose == "retune"), row
            plan[plot][name] = item
    return plan


def economy_roots(args):
    ff, compat = args.firefall_root.resolve(), args.compat_root.resolve()
    if getattr(args, "load_order", None):
        mods = [Path(m["path"]).resolve() for m in json.loads(read(args.load_order))["enabledMods"]]
        # A detached checkout must occupy the installed mod's actual slot, not
        # silently validate the installed copy or append itself after overrides.
        own_id = json.loads(read(ROOT / ".metadata/metadata.json"))["id"]
        slots = [i for i, mod in enumerate(mods)
                 if json.loads(read(mod / ".metadata/metadata.json")).get("id") == own_id]
        assert len(slots) == 1, (own_id, slots)
        mods[slots[0]] = ROOT
        candidates = mods
    else:
        mods = None
        candidates = [p.parent.parent for p in ff.parent.glob("*/.metadata/metadata.json")]
    tech = args.techres_root
    if tech is None:
        matches = [p for p in candidates if json.loads(read(p / ".metadata/metadata.json")).get("id") == "tech.res"]
        assert len(matches) == 1, "supply --techres-root for the installed Tech & Res data root"
        tech, = matches
    tech = tech.resolve()
    assert json.loads(read(tech / ".metadata/metadata.json"))["id"] == "tech.res"
    roots = [args.game_root.resolve(), *(mods if mods is not None else [tech, ff, compat, ROOT])]
    assert roots.index(tech) < roots.index(ff) < roots.index(compat) < roots.index(ROOT)
    return roots


def naval_inputs(roots, ships):
    """Read crew, technology and fully staffed capacity from the visible 1.15 files."""
    crews, unlocks = {}, {}
    for path in layered_files(roots, "common/ship_types"):
        for key, _, body in entries(parse(path)):
            name = key.split(":")[-1]
            if name not in ships:
                continue
            fields = mapping(body)
            # A damage-only INJECT supplies no new crew value. A full
            # replacement, in contrast, must supply the whole ship profile.
            if key.startswith("INJECT:"):
                assert name in crews, (path, key)
            else:
                assert key == name or key.startswith(("REPLACE:", "REPLACE_OR_CREATE:")), key
                assert "unlocking_technologies" in fields and "ship_crew_max_add" in mapping(fields["modifier"])
            modifiers = mapping(fields.get("modifier", []))
            if "ship_crew_max_add" in modifiers:
                crews[name] = int(modifiers["ship_crew_max_add"])
            if "unlocking_technologies" in fields:
                unlocks[name] = set(fields["unlocking_technologies"])
    assert crews.keys() == unlocks.keys() == ships, ships - crews.keys()
    group = "pmg_base_building_naval_administration"
    pm = "pm_simple_sailor_recruitment"
    building = merged(roots, "buildings", {"building_naval_administration"})["building_naval_administration"]
    assert building["recruits_sailors"] == "yes" and group in building["production_method_groups"]
    assert pm in merged(roots, "production_method_groups", {group})[group]["production_methods"]
    method = merged(roots, "production_methods", {pm})[pm]
    workforce = mapping(mapping(method["building_modifiers"])["level_scaled"])
    assert workforce["building_employment_soldiers_add"] == "900"
    assert workforce["building_employment_officers_add"] == "100"
    capacity = int(mapping(mapping(method["country_modifiers"])["workforce_scaled"])["country_sailors_max_add"])
    assert capacity == 1000
    return crews, unlocks, capacity


def land_shares(lands, prime, impassable, prime_weight):
    """1.15.3 RecalcStateLandCoverage. Only the largest holding receives rounding dust."""
    weights = {}
    for tag, land in lands.items():
        passable = land - impassable
        weights[tag] = len(passable - prime) + prime_weight * len(passable & prime)
    total = sum(weights.values())
    if not total:
        return dict.fromkeys(lands, 0)
    shares = {tag: int(weight * SCALE // total) for tag, weight in weights.items()}
    maximum = max(weights.values())
    largest = [tag for tag, w in weights.items() if w == maximum]
    if len(largest) == 1:
        shares[largest[0]] += SCALE - sum(shares.values())
    # For tied largest holdings do not rely on engine state ID order.
    return shares


def routed_laws(body, tag, profiles):
    """Evaluate the restricted country-definition selector emitted for Firefall's profiles."""
    if body[0] != "if":
        return body
    selected = []
    for i, (branch, op, row) in enumerate(entries(body)):
        if branch == "else":
            continue
        assert branch == ("if" if not i else "else_if") and op == "="
        condition, action = entries(row)
        assert condition[:2] == ("limit", "=")
        tests, = entries(condition[2])
        assert tests[:2] == ("OR", "=")
        for key, operator, value in entries(tests[2]):
            assert (key, operator) == ("country_definition", "=") and value.startswith("cd:")
            if value == "cd:" + tag:
                assert action[0].startswith("ffpa_opening_") and action[1:] == ("=", "yes")
                selected.append(profiles[action[0]])
    assert len(selected) == 1, (tag, "missing or ambiguous law branch")
    return selected[0]


def expand_opening_effect(body, profiles, params=None):
    """Expand nested ffpa_opening_* helpers and $PARAM$ substitutions flat."""
    params = params or {}
    out = []
    for cmd, op, arg in entries(body):
        if isinstance(arg, str):
            for k, v in params.items():
                arg = arg.replace(f"${k}$", v)
        if cmd in profiles and cmd.startswith("ffpa_opening_"):
            sub_params = {}
            if isinstance(arg, list):
                for pk, pop, pv in entries(arg):
                    assert pop == "=" and isinstance(pv, str), (cmd, pk, pv)
                    sub_params[pk] = pv
            else:
                assert arg == "yes", (cmd, arg)
            out.extend(expand_opening_effect(profiles[cmd], profiles, sub_params))
        else:
            out.append((cmd, op, arg))
    return out


def country_start(roots, firefall, active, generated):
    """Replay the Firefall profiles and explicit grants in visible country histories."""
    profiles = {}

    def inputs(folder, layers):
        paths = {p.name: p for p in layered_files(layers, folder)}
        for path in generated or {}:
            if path.parent == Path(folder):
                paths[path.name] = ROOT / path
        for _, path in sorted(paths.items()):
            data = (generated or {}).get(path.relative_to(ROOT)) if ROOT in path.parents else None
            yield path, data.decode("utf-8-sig") if data is not None else read(path)

    for path, source in inputs("common/scripted_effects", roots):
        if not re.search(r"(?m)^\s*(?:\w+:)?tff_(?:tech|laws)_\w+\s*=", source):
            continue
        for key, _, body in entries(parse_text(source, path)):
            name = key.split(":")[-1]
            if name.startswith(("tff_tech_", "tff_laws_", "ffpa_opening_")):
                if key == name:
                    assert name not in profiles, (path, key)
                else:
                    assert key == "REPLACE:" + name and name in profiles, (path, key)
                    if name.startswith("tff_laws_"):
                        assert list(entries(body))[-1] == ("else", "=", profiles[name]), (path, "changed fallback", name)
                profiles[name] = body
    laws = merged(roots, "laws")
    technologies, legislation = defaultdict(set), defaultdict(dict)
    clinic_investment = set()
    for path, source in inputs("common/history/countries", roots[roots.index(firefall):]):
        data = parse_text(source, path)
        for key, op, body in entries(mapping(data)["COUNTRIES"]):
            tag = key.removeprefix("c:")
            if tag not in active:
                continue
            if path == ROOT / CLINICS:
                assert key == "c:" + tag and op == "?=" and tag not in clinic_investment, (path, key)
                assert legislation[tag].get("lawgroup_health_system") == "law_ffpa_primary_care_clinics", tag
                assert {"medical_degrees", "pharmaceuticals", "quinine"} <= technologies[tag], (tag, "clinic tech")
                refresh, invest = entries(body)
                assert refresh == ("ffpa_set_clinic_ceiling", "=", "yes"), (tag, refresh)
                assert invest[:2] == ("set_institution_investment_level", "="), (tag, invest)
                assert list(entries(invest[2])) == [("institution", "=", "institution_health_system"),
                                                    ("level", "=", "1")], (tag, invest)
                clinic_investment.add(tag)
                continue
            for effect, _, value in entries(body):
                if effect in profiles:
                    assert value == "yes", (tag, effect, value)
                    commands = expand_opening_effect(routed_laws(profiles[effect], tag, profiles), profiles)
                else:
                    commands = [(effect, "=", value)]
                for command, _, arg in commands:
                    if command == "add_technology_researched":
                        technologies[tag].add(arg)
                    elif command == "activate_law":
                        law = arg.removeprefix("law_type:")
                        group = laws[law]["group"]
                        assert group not in legislation[tag], (tag, group, law)
                        legislation[tag][group] = law
                    else:
                        assert command == "add_modifier", (tag, command)
    assert technologies.keys() == legislation.keys() == active, "missing opening country profile"
    clinics = {t for t, row in legislation.items() if "law_ffpa_primary_care_clinics" in row.values()}
    assert clinic_investment == clinics, ("clinic investment", clinic_investment ^ clinics)
    effective = {}
    exceptions = set()
    for tag, groups in legislation.items():
        selected = set(groups.values())
        selected.update(laws[k]["parent"] for k in groups.values() if "parent" in laws[k])
        for name in selected:
            fields = laws[name]
            missing = set(fields.get("unlocking_technologies", [])) - technologies[tag]
            conflicts = set(fields.get("disallowing_laws", [])) & selected
            required = set(fields.get("unlocking_laws", []))
            assert not conflicts, (tag, name, conflicts)
            assert not required or required & selected, (tag, name, required)
            exceptions.update((tag, name, tech) for tech in missing)
        effective[tag] = selected
    expected = {item for item in LAW_TECH_EXCEPTIONS if item[0] in active}
    assert exceptions == expected, ("unexpected law prerequisites", exceptions - expected,
                                    "stale technology exceptions", expected - exceptions)
    # Keep explicit activations in history order, separate from inherited laws.
    return technologies, effective, legislation


class ResourceLimits:
    def __init__(self, roots, firefall, active, generated_history=None):
        self.technologies, self.laws, self.activations = country_start(roots, firefall, active, generated_history)
        targets = EXTRACTION | FARMS | INDUSTRY | {TRADE, SUPPLY}
        buildings = merged(roots, "buildings", targets, append_lists=("production_method_groups",))
        self.groups = {name: buildings[name]["production_method_groups"] for name in targets}
        self.prerequisites, self.forbidden = {}, {}
        for name in targets:
            fields = buildings[name]
            self.prerequisites[name] = set(fields.get("unlocking_technologies", []))
            if name not in {TRADE, SUPPLY}:
                assert not {"can_build_government", "can_build_private"} & fields.keys(), name
            potential = ["is_sea_adjacent", "=", "yes"] if name in MARINE else []
            if name == SHIPYARD:
                potential = ["is_coastal", "=", "yes"]
            assert fields.get("potential", []) == potential, name
            banned = set()
            if "possible" in fields:
                owner, = entries(fields["possible"])
                assert owner[:2] == ("owner", "=")
                clause, = entries(owner[2])
                assert clause[:2] == ("NOT", "=")
                tests = clause[2]
                if tests[:2] == ["OR", "="]:
                    assert len(tests) == 3
                    tests = tests[2]
                for key, op, value in entries(tests):
                    test = "has_law" if name == "building_copper_mine" else "has_law_or_variant"
                    assert (key, op) == (test, "="), (name, key)
                    banned.add(value.removeprefix("law_type:"))
            self.forbidden[name] = banned
        assert buildings[TRADE]["ownership_type"] == "self"
        assert buildings[SUPPLY]["ownership_type"] == "self"
        normal_pm = TRADE_PM.strip('"')
        method = merged(roots, "production_methods", {normal_pm})[normal_pm]
        assert method["is_default"] == "yes" and not method.get("unlocking_technologies")
        for tag in active:
            assert self.allowed(tag, TRADE) and not self.laws[tag] & {
                "law_sakoku", "law_canton_system", "law_isolationism"}, (tag, TRADE)
        weights = [Fraction(m[1]) for p in layered_files(roots, "common/defines")
                   for m in re.finditer(r"(?m)^\s*SPLIT_STATE_PRIME_LAND_WEIGHT\s*=\s*([\d.]+)", read(p))]
        assert weights and weights[-1] > 0
        self.prime_weight = weights[-1]

    def allowed(self, tag, name):
        return (self.prerequisites[name] <= self.technologies[tag]
                and not self.forbidden[name] & self.laws[tag])

    def capacities(self, geo, state, lands, resources=RESOURCES):
        shares = land_shares(lands, geo.prime[state], geo.impassable[state], self.prime_weight)
        for tag, land in lands.items():
            if tag not in self.technologies:
                continue
            coastal = any(geo.edges[p] & geo.seas for p in land)
            yield tag, {b: (geo.resources[state][b] * shares[tag] + SCALE // 2) // SCALE
                        if self.allowed(tag, b) and (b not in MARINE or coastal) else 0
                        for b in resources}


def level(body, state, tag):
    fields = mapping(body)
    if "add_ownership" not in fields:
        return int(fields["level"])
    (kind, _, owner), = entries(fields["add_ownership"])
    values = mapping(owner)
    assert values["country"] == f'"c:{tag}"', (state, tag, values)
    if kind == "building":
        assert values["type"] == fields["building"] and values["region"] == f'"{state}"', (state, tag, values)
    else:
        assert kind == "country", (state, tag, kind)
    return int(values["levels"])


def population_target(pop):
    return 1 + (pop >= 500_000) + (pop >= 1_500_000)
