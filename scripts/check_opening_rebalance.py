#!/usr/bin/env python3
"""Check shipped, layered history independently of the generator's selections."""
from collections import Counter, defaultdict
from pathlib import Path
import re
import json
import struct

import opening_spec as spec
from check_opening_politics import check_institutions, check_profiles, check_relations, check_resettlement
from opening_politics import CLINICS, DIPLOMACY, ISLAND_HISTORY, LAWS, PRINCIPAL
from generate_opening_rebalance import (COUNTRY_DEFS, ENCLAVE_MIGRATION, FORMATIONS, OBJECTIVES,
                                        arguments, connected)
from opening_economy import (ALASKA, COMPENSATION, COUNTRY_HISTORY, EXTRACTION, FARMS, FISH,
                             INDUSTRY, LOG, SCALE, SHIPYARD, SUPPLY, SUPPLY_PM, TRADE, TRADE_PM,
                             WATER, ResourceLimits, economy_roots, land_shares, level, naval_inputs,
                             population_target, production_plan)
from opening_world import (RESOURCES, SPARSE_FILE, Geography, History, history_path,
                           layered_files, read, read_defs)
from pdx_script import ROOT, entries, mapping, merged, parse

SUBSIDY = "ffpa_enclave_fleet_subsidy_"
FLEET_NAME = "ffpa_enclave_fleet_"
ENCLAVE_QUOTA = "ffpa_enclave_migration_quota"


def check_localization(tags, firefall, active):
    collections = []
    for lang in ("english", "simp_chinese"):
        found = {}
        for path in sorted((ROOT / "localization" / lang).rglob("*.yml")):
            assert path.read_bytes().startswith(b"\xef\xbb\xbf"), path
            lines = read(path).splitlines()
            assert lines[0] == "l_" + lang + ":"
            for line in lines[1:]:
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                match = re.match(r'^\s*([^\s:]+):\d*\s+"(.+)"\s*$', line)
                assert match and match[1] not in found, (path, line)
                found[match[1]] = match[2]
        collections.append(set(found))
        for tag, names in spec.NAMES.items():
            assert found[tag] == names[0 if lang == "english" else 1] and found[tag + "_ADJ"] == found[tag]
        distinct = set(PRINCIPAL) | set("CHI USA RUS BHT BRZ IDN GBR FRA GER GRE BYZ TUR".split()) | {spec.ISLAND}
        descriptions = {found[t + "_FLAVOR_TEXT"] for t in distinct}
        assert len(descriptions) == len(distinct) and all("$" not in s and len(s) > 30 for s in descriptions)
        baseline = {}
        for name in ("country_flavor_text", "tff_objectives"):
            path = firefall / "localization" / lang / f"{name}_l_{lang}.yml"
            baseline.update(re.findall(r'^\s*([^\s:]+):\d*\s+"(.+)"\s*$', read(path), re.M))
        strings = baseline | found
        for tag in active - distinct:
            assert strings[tag + "_FLAVOR_TEXT"] == "$TFF_CITY_FLAVOR_TEXT$", tag
        for key, _, body in entries(parse(ROOT / OBJECTIVES)):
            group = key.removeprefix("objective_tff_")
            category = {"survivors": "SURVIVOR", "state_regimes": "STATE", "city_states": "CITY"}[group]
            generic = "TFF_" + category + "_FLAVOR_TEXT"
            assert generic in found and found[key + "_desc"] == "$" + generic + "$"
            for tag in mapping(body)["recommended_tags"]:
                assert "$" + tag + "$" in strings[key + "_name_" + tag], tag
                assert "$" + tag + "_FLAVOR_TEXT$" in strings[key + "_desc_" + tag], tag
    assert collections[0] == collections[1]
    assert tags | {t + "_ADJ" for t in tags} <= collections[0]
    assert {SUBSIDY + "major", SUBSIDY + "mid"} | {FLEET_NAME + t for t in spec.FLEET_REGIONS} <= collections[0]
    assert {ENCLAVE_QUOTA, ENCLAVE_QUOTA + "_desc"} <= collections[0]
    return len(collections[0])


def check_objectives(compat, active, visible):
    expected = parse(compat / OBJECTIVES)
    for key, _, body in entries(expected):
        fields = mapping(body)
        assert fields.get("illustration"), (key, "missing 1.15 illustration")
        assert fields.get("enabled_background"), (key, "missing 1.15 start card")
        slug = key.removeprefix("objective_tff_")
        for field, folder, suffix, w, h in (
            ("illustration", "illustrations/journal", "strip", 1108, 300),
            ("enabled_background", "icons/objectives", "portrait", 779, 1327),
        ):
            art = Path("gfx/interface") / folder / f"ffcb_{slug}_{suffix}.dds"
            assert body.count(field) == 1 and body[body.index(field) + 1] == "="
            body[body.index(field) + 2] = f'"{art.as_posix()}"'
            raw = (ROOT / art).read_bytes()
            assert raw[:4] == b"DDS " and struct.unpack_from("<II", raw, 12) == (h, w)
            levels = max(w, h).bit_length()
            assert struct.unpack_from("<I", raw, 28)[0] == levels
            strip = suffix == "strip"
            fmt = ((32, 4, b"DXT5", 0, 0, 0, 0, 0) if strip else
                   (32, 0x41, bytes(4), 32, 0xff0000, 0xff00, 0xff, 0xff000000))
            assert struct.unpack_from("<II4s5I", raw, 76) == fmt, art
            length = 128
            for i in range(levels):
                lw, lh = max(1, w >> i), max(1, h >> i)
                length += ((lw + 3) // 4) * ((lh + 3) // 4) * 16 if strip else lw * lh * 4
            assert len(raw) == length, art
        tags = fields["recommended_tags"]
        if key == "objective_tff_state_regimes":
            i = tags.index(spec.PARIS)
            tags[i:i + 1] = ["ZZZRHONE", "ZZZURAL"]
            assert set(spec.REGIMES) <= active
        tags[:] = [tag for tag in tags if tag in active]
        if key == "objective_tff_survivors":
            tags.append("WWA")
            assert len(tags) == 13 and set(tags) == spec.SURVIVORS
        elif key == "objective_tff_state_regimes":
            assert len(tags) == 9 and set(tags) <= PRINCIPAL.keys() - spec.SURVIVORS
        elif key == "objective_tff_city_states":
            assert len(tags) == 11 and set(tags).isdisjoint(PRINCIPAL)
        assert len(set(tags)) == len(tags), key
    assert ROOT / OBJECTIVES in visible, f"shadowed {OBJECTIVES}"
    assert parse(ROOT / OBJECTIVES) == expected, f"{OBJECTIVES} differs from filtered compatibility objectives"
    city_tags = mapping(mapping(expected)["objective_tff_city_states"])["recommended_tags"]
    assert "ZZZSHAOZHOUPORT" in city_tags and "ZZZSHAOZHOUMINE" not in city_tags

    owned = mapping(expected)
    seen = set()
    total = 0
    for path in visible:
        for key, _, body in entries(parse(path)):
            target = key.split(":")[-1]
            if target in owned:
                assert path == ROOT / OBJECTIVES and key == target and key not in seen, (path, key)
                seen.add(key)
            for field, _, tags in entries(body):
                if field == "recommended_tags":
                    inactive = set(tags) - active
                    assert not inactive, (path, key, sorted(inactive))
                    total += len(tags)
    print(f"PASS {len(seen)} Firefall objectives with local start and journal illustrations; "
          f"all {total} recommended starts own land and are recognized")


def check_playset(args, roots, new, active):
    firefall, compat = args.firefall_root.resolve(), args.compat_root.resolve()
    assert all(r.is_dir() for r in roots) and roots.index(firefall) < roots.index(compat) < roots.index(ROOT)
    after_firefall = roots[roots.index(firefall):]
    resets = [json.loads(read(r / ".metadata/metadata.json")).get("game_custom_data", {}).get("replace_paths", [])
              for r in after_firefall]
    assert not any("common/scripted_effects" in paths for paths in resets[1:])
    assert ROOT / LAWS in layered_files(roots, "common/scripted_effects")
    required = [COUNTRY_DEFS, COUNTRY_HISTORY, ENCLAVE_MIGRATION, CLINICS, ISLAND_HISTORY, DIPLOMACY,
                Path(SPARSE_FILE), OBJECTIVES, FORMATIONS,
                Path("common/history/buildings") / COMPENSATION, Path("common/history/pops") / COMPENSATION]
    required.extend(history_path(kind) for kind in ("states", "pops", "buildings"))
    for directory in sorted({path.parent.as_posix() for path in required}):
        assert directory in resets[0]
        start = max(i for i, paths in enumerate(resets)
                    if any(directory == p or directory.startswith(p + "/") for p in paths))
        visible = layered_files(after_firefall[start:], directory)
        for path in required:
            if path.parent.as_posix() == directory:
                assert ROOT / path in visible, f"shadowed {path}"
        if directory == "common/objectives":
            check_objectives(compat, active, visible)
        elif directory == "common/country_definitions":
            base = firefall / "common/country_definitions/tff_countries.txt"
            assert base in visible, base
            for p in visible:
                if p == ROOT / COUNTRY_DEFS:
                    continue
                for key, _, body in entries(parse(p)):
                    tag = key.split(":")[-1]
                    assert tag not in new, (p, tag)
                    if p != base and tag in active:
                        fields = mapping(body)
                        if not key.startswith("INJECT:") or "country_type" in fields:
                            assert fields.get("country_type") == "recognized", (p, tag)
        elif directory == "common/history/countries":
            profiles = defaultdict(list)
            for path in visible:
                for key, _, body in entries(mapping(parse(path))["COUNTRIES"]):
                    tag = key.removeprefix("c:")
                    if tag in spec.SURVIVORS:
                        profiles[tag].extend(k for k, _, v in entries(body)
                                             if k.startswith("tff_tech_") and v == "yes")
                    if path != ROOT / COUNTRY_HISTORY:
                        assert not any(k == "add_modifier" and mapping(v)["name"].startswith(SUBSIDY)
                                       for k, _, v in entries(body)), (path, tag)
            for tag in spec.SURVIVORS:
                assert profiles[tag] == ["tff_tech_advanced" if tag in spec.CORE else "tff_tech_mid"], tag
        elif directory == "common/history/military_formations":
            for path in visible:
                if path != ROOT / FORMATIONS:
                    for key, _, body in entries(mapping(parse(path))["MILITARY_FORMATIONS"]):
                        if key.removeprefix("c:") in spec.SURVIVORS:
                            assert all(mapping(b).get("type") != "fleet" for k, _, b in entries(body)
                                       if k == "create_military_formation"), (path, key)
        else:
            for p in visible:
                if ROOT in p.parents:
                    continue
                assert not re.search(r"(?m)^\s*(create_(state|pop|building)|region_state:)", read(p)), p
    print(f"PASS effective opening history and new tag uniqueness across {len(roots)-1} enabled mods")


def check_supply(roots, method):
    modifiers = mapping(method["building_modifiers"])
    goods = "wood water iron coal sulfur bauxite lead copper commonores oil".split()
    assert mapping(modifiers["workforce_scaled"]) == {f"goods_output_{g}_add": "200" for g in goods}
    assert mapping(modifiers["level_scaled"]) == {"building_employment_machinists_add": "10000"}
    # Verify the upstream yearly fallback is still visible and checks the whole country.
    action = "ztr_main_script_on_yearly_pulse"
    path, = [p for p in layered_files(roots, "common/on_actions") if action in read(p)]
    hooks = mapping(parse(path))
    assert action in mapping(hooks["on_yearly_pulse"])["on_actions"]
    effect = mapping(hooks[action])["effect"]
    creation, = [mapping(row) for k, _, row in entries(effect) if k == "every_country" and "capital" in row]
    assert mapping(mapping(creation["limit"])["NOT"]) == {"has_building": SUPPLY}
    assert ("year", ">", "1950") in entries(mapping(creation["limit"])["OR"])
    assert mapping(mapping(creation["capital"])["create_building"]) == {"building": f'"{SUPPLY}"', "level": "1"}


def check_production(world, defs, active, geo, limits, roots):
    plan = production_plan()
    groups = merged(roots, "production_method_groups", {g for gs in limits.groups.values() for g in gs},
                    append_lists=("production_methods",))
    selected = {pm for changes in plan.values() for item in changes.values() for pm in item.methods}
    methods = merged(roots, "production_methods", selected | {SUPPLY_PM})
    check_supply(roots, methods[SUPPLY_PM])

    def check_methods(tag, name, choices):
        assert limits.allowed(tag, name), (tag, name)
        used = set()
        for pm in choices:
            group, = [g for g in limits.groups[name] if pm in groups[g]["production_methods"]]
            assert group not in used, (tag, name, group)
            used.add(group)
            fields = methods[pm]
            assert set(fields.get("unlocking_technologies", [])) <= limits.technologies[tag], (tag, pm)
            assert not set(fields.get("disallowing_laws", [])) & limits.laws[tag], (tag, pm)
            required = set(fields.get("unlocking_laws", []))
            assert not required or required & limits.laws[tag], (tag, pm)

    sites = defaultdict(dict)
    # The existing Perth industries and metal shipyards are checked independently by check_naval_buildings.
    legacy = {(defs[t]["capital"], t, SHIPYARD) for t in spec.FLEET_REGIONS}
    legacy.update((spec.PERTH, "WWA", "building_" + b)
                  for b in ("tooling_workshop", "motor_industry", "steel_mill", "wheat_farm"))
    capitals = Counter()
    for plot, rows in world.buildings.items():
        state, tag = plot
        for row in rows:
            fields = mapping(row)
            name = fields["building"].strip('"')
            if name == SUPPLY:
                assert tag in active and state == defs[tag]["capital"], plot
                assert fields["level"] == "1" and "add_ownership" not in fields, plot
                assert fields["activate_production_methods"] == [f'"{SUPPLY_PM}"'], plot
                check_methods(tag, name, [SUPPLY_PM])
                capitals[tag] += 1
            elif name in EXTRACTION | FARMS | INDUSTRY:
                assert tag in active and name not in sites[plot], (plot, name)
                if name not in RESOURCES and (state, tag, name) not in legacy:
                    assert name in plan.get(plot, {}), ("unplanned production", plot, name)
                sites[plot][name] = row
    assert capitals == dict.fromkeys(active, 1), capitals

    primary, industry, additions, future = Counter(), Counter(), Counter(), Counter()
    retuned = set()
    for plot, changes in plan.items():
        state, tag = plot
        for name, item in changes.items():
            row = sites[plot][name]
            fields = mapping(row)
            assert level(row, state, tag) == item.before + item.add, (plot, name)
            assert "country" in mapping(fields["add_ownership"]) and fields["reserves"] == "1", (plot, name)
            assert fields["activate_production_methods"] == [f'"{pm}"' for pm in item.methods], (plot, name)
            check_methods(tag, name, item.methods)
            if not item.add:
                assert name == LOG and item.methods == ("pm_saw_mills",)
                retuned.add(plot)
                continue
            additions[name] += item.add
            if name in INDUSTRY:
                assert item.before == 0 and item.add == 1, (plot, name)
                industry[tag] += item.add
                if name == SHIPYARD:
                    assert tag not in spec.SURVIVORS and geo.has_sea_coast(state, world.lands[state][tag]), plot
                    assert any(mapping(b)["building"] == '"building_port"' for b in world.buildings[plot]), plot
                    assert item.methods == ("pm_basic_shipbuilding",)
            else:
                primary[tag] += item.add
            if item.purpose == "upgrade":
                future[name] += item.add
        assert ("building_chemical_plant" in changes) == ("building_explosives_factory" in changes), plot
    assert retuned == {("STATE_URGA", "WMN"), ("STATE_ULIASTAI", "WMN")}
    assert future == {"building_steel_mill": 4, "building_alloys_plant": 2, "building_chemical_plant": 6,
                      "building_explosives_factory": 6, "building_glassworks": 6}, future
    assert sum(additions[b] for b in EXTRACTION) == 234 and sum(additions[b] for b in FARMS) == 24
    assert sum(additions[b] for b in RESOURCES) == 226
    assert sum(industry.values()) == 97 and sum(industry[t] for t in spec.SURVIVORS) == 42
    assert spec.SURVIVORS <= industry.keys()
    assert Counter(primary.values()) == {1: 207, 2: 12, 3: 9} and active - primary.keys() == {"ZZZKOLYMACITY"}
    for tag in active:
        assert industry[tag] <= (7 if tag in spec.SURVIVORS else 3), tag
    check_production_capacity(world, geo, limits, plan, sites, primary)
    print(f"PASS {len(capitals)} capital supplies and annual fallback; +234 extraction, +24 agriculture, "
          "+97 industry (42 enclave, 55 other, including 24 for later upgrades)")
    return plan


def check_production_capacity(world, geo, limits, plan, sites, primary):
    # Check all holdings before deciding whether a country needs the agricultural fallback.
    alternatives, agriculture, water = set(), set(), set()
    population = Counter()
    for state, owners in world.lands.items():
        shares = land_shares(owners, geo.prime[state], geo.impassable[state], limits.prime_weight)
        for tag, caps in limits.capacities(geo, state, owners, EXTRACTION):
            plot = state, tag
            population[tag] += sum(world.pops[plot].values())
            changes = plan.get(plot, {})
            levels = Counter({b: level(row, state, tag) for b, row in sites[plot].items()})
            for b, cap in caps.items():
                if plot == ALASKA and b == LOG:
                    assert levels[b] == 2 and b not in changes
                    continue
                assert levels[b] <= cap, (plot, b, levels[b], cap)
                before = changes[b].before if b in changes else levels[b]
                if b != WATER and cap > before:
                    alternatives.add(tag)
            arable = (geo.arable_land[state] * shares[tag] + SCALE // 2) // SCALE
            farms = FARMS & changes.keys()
            if farms:
                assert farms <= geo.arable_resources[state], plot
                assert sum(levels[b] for b in geo.arable_resources[state]) <= arable, plot
                agriculture.add(tag)
            if WATER in changes:
                water.add(tag)
            if tag == "ZZZQUEBECWOOD":
                # Val-d'Or can now mine one level before falling back to wheat.
                assert levels["building_commonores_mine"] == levels["building_wheat_farm"] == 1, plot
                assert all(levels[b] == cap for b, cap in caps.items() if b != WATER), plot
            if tag in {"ZZZEGYPTIANDESERTMINE", "ZZZKOLYMACITY"}:
                assert arable == 0 and caps[WATER] == int(tag == "ZZZEGYPTIANDESERTMINE"), plot
    assert len(agriculture) == 18 and water == {"ZZZEGYPTIANDESERTMINE"}
    assert agriculture & alternatives == {"ZZZQUEBECWOOD"}
    assert population.keys() - alternatives == (agriculture - {"ZZZQUEBECWOOD"}) | water | {"ZZZKOLYMACITY"}
    for tag, pop in population.items():
        assert primary[tag] <= population_target(pop), (tag, pop, primary[tag])


def check_economy(world, base, defs, active, geo, limits, roots):
    plan = check_production(world, defs, active, geo, limits, roots)
    overlay = History()
    overlay.load(ROOT / "common/history/buildings" / COMPENSATION, "buildings")
    locked = [(plot, mapping(row)["building"], level(row, *plot))
              for plot, rows in overlay.buildings.items() for row in rows
              if mapping(row)["building"].strip('"') in (*RESOURCES, TRADE)]
    assert locked == [(ALASKA, f'"{LOG}"', 2)], locked
    capitals = Counter()
    placed = defaultdict(dict)
    for (state, tag), rows in world.buildings.items():
        for row in rows:
            fields = mapping(row)
            name = fields["building"].strip('"')
            if name == TRADE:
                assert tag in active and state == defs[tag]["capital"], (state, tag)
                assert level(row, state, tag) == 1 and "building" in mapping(fields["add_ownership"])
                assert fields.get("activate_production_methods") == [TRADE_PM]
                capitals[tag] += 1
            elif name in RESOURCES:
                assert tag in active and name not in placed[state, tag], (state, tag, name)
                # Audit the original population allocation separately from the national additions.
                change = plan.get((state, tag), {}).get(name)
                n = level(row, state, tag) - (change.add if change else 0)
                if n:
                    placed[state, tag][name] = n
    assert capitals == dict.fromkeys(active, 1), capitals
    totals, by_type = Counter(), defaultdict(Counter)
    for state, owners in world.lands.items():
        for tag, caps in limits.capacities(geo, state, owners):
            plot = state, tag
            levels = placed[plot]
            for b, n in levels.items():
                assert n > 0 and limits.allowed(tag, b), (plot, b, n)
                if b == FISH:
                    assert any(geo.edges[p] & geo.seas for p in owners[tag]), (plot, b)
                if plot == ALASKA and b == LOG:
                    assert n == 2, (plot, b, n)
                else:
                    assert n <= caps[b], (plot, b, n, caps[b])
            legal_existing = Counter()
            for row in base.buildings.get(plot, []):
                b = mapping(row)["building"].strip('"')
                if b in RESOURCES:
                    legal_existing[b] += level(row, state, tag)
            if plot == ALASKA:
                # The later file alone supplies these two historical levels.
                caps[LOG] = legal_existing[LOG] = 2
            retained = sum(min(n, caps[b]) for b, n in legal_existing.items())
            target = max(population_target(sum(world.pops[plot].values())), retained)
            total = sum(levels.values())
            assert total == min(target, sum(caps.values())) and total <= 3, (plot, total, target, caps)
            for b in RESOURCES:
                n = levels.get(b, 0)
                floor = min(legal_existing[b], caps[b])
                assert n >= floor, (plot, b)
                if n > floor:
                    assert all(levels.get(other, 0) >= n - 1 for other in RESOURCES
                               if levels.get(other, 0) < caps[other]), (plot, b, levels, caps)
                by_type[b][n] += 1
            totals[total] += 1
    sites = sum(len(owners.keys() & active) for owners in world.lands.values())
    assert sum(totals.values()) == sites
    assert totals == {0: 8, 1: 65, 2: 104, 3: 59}, totals
    print(f"PASS {len(capitals)} capital trade centers; {sites} recognized holdings; "
          f"base resource levels 0/1/2/3: {[totals[n] for n in range(4)]}")
    for b in RESOURCES:
        print(f"  {b}: holdings at 0/1/2/3: {[by_type[b][n] for n in range(4)]}; "
              f"levels: {sum(n * count for n, count in by_type[b].items())}")


def check_enclave_land(world, base, defs, geo, population, culture_roots):
    state = spec.PERTH
    assert defs["WWA"] == dict(color=["46", "112", "138"], country_type="recognized",
                               tier="principality", cultures=["australian"], religion="protestant",
                               capital=state)
    assert geo.hubs[state]["city"] == "x835810" and geo.hubs[state]["port"] == "x79C4FB"
    assert geo.naval_exits["STATE_VICTORIA"] == geo.naval_exits["STATE_TASMANIA"] == "3122"
    assert geo.edges["x11C030"] & geo.edges[geo.hubs["STATE_TASMANIA"]["port"]] & geo.seas
    for s, tag, hub, count in ((state, "WWA", "x835810", 549),
                               ("STATE_SOUTH_AUSTRALIA", "WTS", "x90DF50", 205),
                               ("STATE_VICTORIA", "WTS", "x11C030", 62)):
        original = base.lands[s]["K48"]
        land = world.lands[s][tag]
        assert len(original) == count and hub in land and land <= original
        assert not land & geo.impassable[s] and connected(hub, land, geo.edges) == land
        assert world.lands[s]["K48"] == original - land
        mainland = connected(hub, original, geo.edges)
        assert len(original - mainland) == (2 if s == "STATE_SOUTH_AUSTRALIA" else 0)
        rest = mainland - land
        assert connected(min(rest), rest, geo.edges) == rest, s
        coast = {p for p in land if geo.edges[p] & geo.seas}
        assert hub in coast and connected(hub, coast, geo.edges) == coast
        assert not world.buildings.get((s, "K48")) and min(world.pops[s, "K48"].values()) > 0
        if tag == "WWA":
            assert len(land) == 12 and len(coast) == 5 and "x79C4FB" in rest
            assert "x49C9C9" in geo.edges[hub] & geo.edges["x79C4FB"] & geo.seas
            original_pop = sum(base.pops[s, "K48"].values())
            assert sum(world.pops[s, "K48"].values()) == original_pop - original_pop * len(land) // count
            assert population[tag] == 2_947_600
            people = world.pops[s, tag]
            cultures = {dict(attrs)["culture"] for attrs in people}
            available = {k for p in layered_files(culture_roots, "common/cultures") for k, _, _ in entries(parse(p))}
            assert len(cultures) > 1 and cultures <= available, cultures - available
            assert sum(n for attrs, n in people.items() if dict(attrs)["culture"] == "australian") > population[tag] * .9
            assert {"soldiers", "officers", "machinists", "engineers", "farmers", "academics"} <= {
                dict(attrs).get("pop_type") for attrs in people}
        else:
            assert geo.hubs[s]["port"] == hub and len(land) == len(coast) == 2
            assert sum(world.pops[s, tag].values()) == spec.FOOTHOLDS[s]
            assert world.pops[s, tag] + world.pops[s, "K48"] == base.pops[s, "K48"]
    assert population["WTS"] == 2_947_431
    assert world.pops["STATE_TASMANIA", "WTS"] == base.pops["STATE_TASMANIA", "WTS"]

    assert set(world.lands["STATE_YUKON_TERRITORY"]) == {"M32"}
    for tag, target in spec.REINFORCEMENTS.items():
        assert population[tag] == target, (tag, population[tag], target)
        original, final = Counter(), Counter()
        for (s, t), counts in base.pops.items():
            if t == tag:
                # The unchanged sparse overlay resettles Yukon's WAK population in Alaska.
                state = ALASKA[0] if tag == "WAK" else s
                original.update({(state, attrs): n for attrs, n in counts.items()})
        for (s, t), counts in world.pops.items():
            if t == tag:
                final.update({(s, attrs): n for attrs, n in counts.items()})
        total = sum(original.values())
        assert original.keys() == final.keys()
        assert all(abs(final[k] * total - n * target) < total for k, n in original.items()), tag
    for plot, counts in base.pops.items():
        if plot[1] in spec.SURVIVORS - spec.REINFORCEMENTS.keys():
            assert world.pops[plot] == counts, plot
    print("PASS Perth 12 connected provinces, 2 Tasman coastal pairs, K48 components and population transfers; "
          "5 proportional reinforcements including Alaska compensation")


def check_enclave_assets(roots):
    flag = ROOT / "common/flag_definitions/zzzz_ffpa_wwa_flags.txt"
    arms = ROOT / "common/coat_of_arms/coat_of_arms/zzzz_ffpa_wwa_coa.txt"
    grants = ROOT / "common/static_modifiers/ffpa_enclave_fleet_modifiers.txt"
    for path, keys in ((flag, {"WWA"}), (arms, {"WWA"}), (grants, {SUBSIDY + "major", SUBSIDY + "mid"})):
        visible = layered_files(roots, path.parent.relative_to(ROOT))
        assert path in visible and Counter(k for k, _, _ in entries(parse(path))) == dict.fromkeys(keys, 1)
        for other in visible:
            if path != other:
                assert not re.search(r"(?m)^\s*(?:\w+:)?(?:" + "|".join(keys) + r")\s*=", read(other)), other
    definition = mapping(mapping(parse(flag))["WWA"])["flag_definition"]
    assert mapping(definition)["coa"] == "WWA"
    coa = mapping(parse(arms))["WWA"]
    assets = roots[0] / "gfx/coat_of_arms"
    assert (assets / "patterns" / mapping(coa)["pattern"].strip('"')).is_file()
    textures = {mapping(row)["texture"].strip('"') for k, _, row in entries(coa) if k == "colored_emblem"}
    assert {"ce_southern_cross_australia.dds", "ce_swan.dds"} <= textures
    assert all((assets / "colored_emblems" / name).is_file() for name in textures)
    modifiers = mapping(parse(grants))
    for tier, income in (("major", "25000"), ("mid", "18000")):
        fields = mapping(modifiers[SUBSIDY + tier])
        assert (roots[0] / fields.pop("icon")).is_file()
        assert fields == dict(country_tax_income_add=income, country_navy_goods_cost_mult="-0.25")


def check_migration(roots, history_layers):
    # Only the destination threshold and the unemployment deduction differ from vanilla.
    def migration_values(layers):
        return {key: value for path in layered_files(layers, "common/defines")
                for group, _, body in entries(parse(path)) if group == "NPops"
                for key, _, value in entries(body) if "MIGRA" in key or "CULTURAL_COMMUNITY" in key}

    expected = migration_values(roots[:1])
    assert expected["MARKET_MIGRATION_STATE_ATTRACTION_FRACTION"] == "0.75"
    assert expected["MIGRATION_MAX_PER_STATE_UNEMPLOYMENT_TARGET_FRACTION"] == "0.05"
    expected["MARKET_MIGRATION_STATE_ATTRACTION_FRACTION"] = "0.5"
    expected["MIGRATION_MAX_PER_STATE_UNEMPLOYMENT_TARGET_FRACTION"] = "0.1"
    actual = migration_values(roots)
    assert actual == expected, actual.items() ^ expected.items()

    modifier = merged(roots, "static_modifiers", {ENCLAVE_QUOTA})[ENCLAVE_QUOTA]
    assert (roots[0] / modifier["icon"]).is_file()
    assert modifier["state_migration_quota_mult"] == "-0.5"
    assert modifier["country_mass_migration_attraction_mult"] == "-0.5"
    grants = Counter()
    for path in layered_files(history_layers, "common/history/countries"):
        for country, op, body in entries(mapping(parse(path))["COUNTRIES"]):
            for key, _, value in entries(body):
                if key == "add_modifier" and ENCLAVE_QUOTA in value:
                    assert path == ROOT / ENCLAVE_MIGRATION and op == "?=", (path, country)
                    assert value == ["name", "=", ENCLAVE_QUOTA], (country, value)
                    grants[country] += 1
    assert grants == Counter("c:" + tag for tag in spec.SURVIVORS), grants
    print(f"PASS {len(actual)} migration and community defines, 50% destination threshold, "
          "1 fewer weekly arrival per 10 unemployed workers, "
          f"{len(grants)} permanent enclave quotas, no other recipients")


def check_naval_buildings(world, defs, roots, limits):
    facilities = defaultdict(dict)
    for (s, tag), rows in world.buildings.items():
        for row in rows:
            name = mapping(row)["building"].strip('"')
            if name == "building_naval_administration":
                assert tag in spec.FLEET_REGIONS and s == defs[tag]["capital"]
            if tag in spec.SURVIVORS:
                assert name not in facilities[s, tag], (s, tag, name)
                facilities[s, tag][name] = row
    for state in spec.FOOTHOLDS:
        assert level(facilities[state, "WTS"]["building_port"], state, "WTS") == 1
    perth = facilities[spec.PERTH, "WWA"]
    for name, n in dict(barrack=20, government_administration=8, power_plant=2, tooling_workshop=2,
                        motor_industry=1, steel_mill=2, wheat_farm=3, university=2, paper_mill=5).items():
        assert level(perth["building_" + name], spec.PERTH, "WWA") == n
    buildings = merged(roots, "buildings", set(perth))
    methods = merged(roots, "production_methods", {pm.strip('"') for row in perth.values()
                     for pm in mapping(row).get("activate_production_methods", [])})
    construction = mapping(methods["pm_metal_shipbuilding"]["country_modifiers"])
    assert int(mapping(construction["workforce_scaled"])["country_ship_construction_add"]) > 0
    levels = {}
    for tag in spec.FLEET_REGIONS:
        capital = defs[tag]["capital"]
        site = facilities[capital, tag]
        required = {"building_port": (2, "pm_basic_port"),
                    "building_shipyard": (2 if tag in spec.CORE else 1, "pm_metal_shipbuilding"),
                    "building_naval_administration": (14 if tag in spec.MAJOR else 8, "pm_simple_sailor_recruitment")}
        for name, (n, pm) in required.items():
            assert level(site[name], capital, tag) == n
            assert mapping(site[name])["activate_production_methods"] == [f'"{pm}"']
        for name in site if tag == "WWA" else required:
            assert set(buildings[name].get("unlocking_technologies", [])) <= limits.technologies[tag], (tag, name)
            for pm in mapping(site[name]).get("activate_production_methods", []):
                assert set(methods[pm.strip('"')].get("unlocking_technologies", [])) <= limits.technologies[tag]
        levels[tag] = level(site["building_naval_administration"], capital, tag)
    return levels


def check_fleets(world, defs, geo, roots, limits, histories):
    assert spec.FLEET_REGIONS.keys() == spec.SURVIVORS - {"WMN"}
    assert spec.MAJOR == set("WNZ WHY WUY WPT WWA WTS WAK".split())
    assert spec.CORE == spec.MAJOR | {"WIS"}
    expected_types = {"ship_type_" + ship for fleet in spec.FLEETS.values() for ship in fleet}
    crews, unlocks, capacity = naval_inputs(roots, expected_types)
    levels = check_naval_buildings(world, defs, roots, limits)
    fleets = {}
    for key, op, body in entries(mapping(parse(ROOT / FORMATIONS))["MILITARY_FORMATIONS"]):
        tag = key.removeprefix("c:")
        assert key == "c:" + tag and op == "?=" and tag not in fleets
        (effect, op, fleet), = entries(body)
        assert (effect, op) == ("create_military_formation", "=")
        fleets[tag] = fleet
    assert fleets.keys() == spec.FLEET_REGIONS.keys()
    total_ships = total_crew = total_capacity = 0
    for tag, fleet in fleets.items():
        capital = defs[tag]["capital"]
        fields = mapping(fleet)
        assert fields["type"] == "fleet" and fields["name"] == FLEET_NAME + tag
        assert fields["hq_region"] == "sr:region_" + geo.region[capital] == "sr:region_" + spec.FLEET_REGIONS[tag]
        assert all(k in {"type", "name", "hq_region", "ship"} for k, _, _ in entries(fleet))
        ships = {}
        for k, _, row in entries(fleet):
            if k == "ship":
                data = mapping(row)
                ship = data["type"].removeprefix("ship_type:")
                assert data["type"] == "ship_type:" + ship and ship not in ships
                assert unlocks[ship] <= limits.technologies[tag], (tag, ship)
                ships[ship] = int(data["count"])
        assert ships == {"ship_type_" + k: n for k, n in spec.fleet_composition(tag).items()}, tag
        demand = sum(crews[k] * n for k, n in ships.items())
        major = tag in spec.MAJOR
        expected = (26, 9200) if major else (17, 5400) if tag == "WIS" else (15, 4900)
        assert (sum(ships.values()), demand) == expected, (tag, ships, demand)
        available = levels[tag] * capacity
        assert available * 100 >= demand * 145, (tag, available, demand)
        total_ships += sum(ships.values())
        total_crew += demand
        total_capacity += available
        effects = list(entries(histories[tag]))
        grants = []
        if tag == "WWA":
            assert effects[:2] == [("tff_laws_survivor_02", "=", "yes"), ("tff_tech_advanced", "=", "yes")]
            effects = effects[2:]
            grants += ["tff_startup_colonization", "tff_startup_income_survivor", "tff_startup_construction_survivor"]
        grants.append(SUBSIDY + ("major" if major else "mid"))
        assert all(k == "add_modifier" and op == "=" for k, op, _ in effects)
        assert [mapping(row) for _, _, row in effects] == [
            dict(name=name, years="100", is_decaying="yes") for name in grants], tag
    assert (total_ships, total_crew, total_capacity) == (259, 89400, 138000)
    print(f"PASS {len(fleets)} fleets, {total_ships} ships, {total_crew} crew, {total_capacity} staffed capacity; "
          "all HQs, technologies, 1.45x reserves, shipyards and decaying grants")


def main():
    args = arguments(check_loaded=True)
    roots = economy_roots(args)
    geo = Geography(args.game_root, args.firefall_root, args.compat_root, roots)
    base = History(args.firefall_root)
    world = History(ROOT)
    world.load(ROOT / SPARSE_FILE, "states")
    for kind in ("pops", "buildings"):
        world.load(ROOT / "common/history" / kind / COMPENSATION, kind)
    defs = read_defs(args.firefall_root)
    new = set()
    for key, _, body in entries(parse(ROOT / COUNTRY_DEFS)):
        tag = key.removeprefix("REPLACE:")
        if tag in defs:
            assert key.startswith("REPLACE:")
        else:
            assert key == tag
            new.add(tag)
        defs[tag] = mapping(body)
    owners = world.owners()
    expected = {p for tags in base.lands.values() for land in tags.values() for p in land}
    assert set(owners) == expected
    assert all(p in geo.provinces[state] for p, (state, tag) in owners.items())
    assert owners["xC02050"] == ("STATE_SOUTH_CAMEROON", "N53")
    tags = {t for _, t in owners.values()}
    active = {t for t in tags if defs[t]["country_type"] == "recognized"}
    assert len(active) == 229
    assert len(spec.TIER2) == 22 and "WWA" in spec.TIER2 and spec.TIER2 | spec.SURVIVORS <= active
    assert spec.SURVIVORS == set("WNZ WIS WTS WAK WPT WMG WHY WPX WMN WGL WFI WUY WWA".split())
    assert spec.SPARSE <= tags - active
    cities = {spec.new_tag(state, hub) for state, hub, _, _ in spec.NEW}
    assert new == cities | {"WWA", "ZZZRHONE", "ZZZURAL"} <= active
    quotas = Counter(geo.region[defs[t]["capital"]] for t in active)
    assert quotas == spec.QUOTAS, quotas
    split = {s for s, v in world.lands.items() if len(active & v.keys()) > 1}
    assert split == {"STATE_ILLINOIS"}, split
    assert spec.ADD.keys() <= active
    for t in active:
        assert defs[t]["cultures"] and set(spec.ADD.get(t, [])) <= set(defs[t]["cultures"])
        assert not set(spec.REMOVE.get(t, [])) & set(defs[t]["cultures"]), t
    cultures = set.union(*(set(defs[t]["cultures"]) for t in active))
    dead = [s for s, v in world.lands.items() if v.keys() - active and not cultures.intersection(world.homelands[s])]
    assert not dead, dead
    assert "arab" in world.homelands["STATE_PALESTINE"] and "jew" in world.homelands["STATE_PALESTINE"]
    frontiers = world.land_frontiers(geo, defs)
    # These countries occupy islands or complete archipelagos. Every other
    # retained country must have a physical FFCS land/strait seed at game start.
    islands = set("WFI WHY WIS WMG WNZ WPX ZZZAZORESFARM ZZZAZORESCITY ZZZBALEARICISLANDSPORT ZZZBERMUDACITY ZZZINDIANOCEANTERRITORY".split())
    for t in active:
        if t in islands and not frontiers[t]:
            continue
        assert any(set(defs[t]["cultures"]) & set(world.homelands[s]) for s in frontiers[t]), t

    population = Counter()
    barracks = Counter()
    coastal = {(s, t) for s, holdings in world.lands.items() for t, land in holdings.items()
               if geo.has_sea_coast(s, land)}
    ports = set()
    assert all(t in world.lands[s] for s, t in world.pops.keys() | world.buildings.keys())
    for (s, t), counts in world.pops.items():
        assert counts and min(counts.values()) > 0
        population[t] += sum(counts.values())
    for (s, t), buildings in world.buildings.items():
        for body in buildings:
            b = mapping(body)
            n = level(body, s, t)
            assert n > 0
            if b["building"] == '"building_port"':
                assert (s, t) in coastal or geo.hubs[s].get("port") in world.lands[s][t], (s, t)
                assert (s, t) not in ports and (t not in cities or n == 1), (s, t, n)
                ports.add((s, t))
            if b["building"] == '"building_barrack"':
                barracks[t] += n
    historical_coastal_ports = {plot for plot in coastal & base.buildings.keys()
                               if any(mapping(b)["building"] == '"building_port"' for b in base.buildings[plot])}
    assert historical_coastal_ports <= ports, historical_coastal_ports - ports
    coastal_countries = {t for _, t in coastal} & active
    missing_ports = coastal_countries - {t for _, t in ports}
    assert not missing_ports, sorted(missing_ports)
    assert all(20 <= barracks[t] <= 25 for t in spec.BARRACKS), barracks
    assert min(population[t] for t in active) >= 150000
    for t in active - spec.SURVIVORS:
        capital = defs[t]["capital"]
        if len(world.lands[capital][t]) <= 5:
            assert population[t] <= 3000000, t
    assert all(4500000 <= population[t] <= 5500000 for t in ("ZZZBUENOSAIRES", "ZZZSOUTHERNMANCHURIA"))
    assert 900000 <= population["ZZZSOUTHCAROLINAMINE"] <= 1000000
    for region in spec.POOL_REGIONS:
        # Recover the original decentralized pool after local retirements and
        # transfers to new cities. The generator applies the 20% cut last.
        before, allocated, after = 0, 0, 0
        for (s, t), counts in base.pops.items():
            if geo.region[s] == region and t not in active:
                before += sum(counts.values())
        for (s, t), counts in world.pops.items():
            if geo.region[s] == region:
                if t in new:
                    allocated += sum(counts.values())
                elif t not in active:
                    after += sum(counts.values())
        assert .75 <= after / (before - allocated) <= .85, (region, before, allocated, after)
    histories = {}
    for key, op, body in entries(mapping(parse(ROOT / COUNTRY_HISTORY))["COUNTRIES"]):
        tag = key.removeprefix("c:")
        assert key == "c:" + tag and op == "?=" and tag not in histories, key
        histories[tag] = body
    assert set(histories) == cities | spec.FLEET_REGIONS.keys() | spec.REGIMES.keys()
    for state, hub, *_ in spec.NEW:
        tag = spec.new_tag(state, hub)
        state = "STATE_" + state
        land = world.lands[state][tag]
        assert len(land) == 5 and connected(geo.hubs[state][hub], land, geo.edges) == land
        donor_remainder = connected(geo.hubs[state][hub], geo.provinces[state], geo.edges) - land
        assert not donor_remainder or connected(min(donor_remainder), donor_remainder, geo.edges) == donor_remainder
        assert 400000 <= population[tag] <= 1500000
        assert set(defs[tag]["cultures"]) & set(world.homelands[state])
        assert defs[tag]["religion"] and defs[tag]["capital"] == state
        assert len(defs[tag]["color"]) == 3 and all(0 <= int(x) <= 255 for x in defs[tag]["color"])
        data = histories[tag]
        assert mapping(data)["tff_tech_low"] == "yes"
        assert any(re.fullmatch("tff_laws_(0[0-9]|10)", k) for k in mapping(data))
        assert {mapping(b)["name"] for k, _, b in entries(data) if k == "add_modifier" and
                mapping(b)["years"] == "100" and mapping(b)["is_decaying"] == "yes"} == {
                    "tff_startup_colonization", "tff_startup_income_city_state", "tff_startup_construction_city_state"}
    firefall = args.firefall_root.resolve()
    limits = ResourceLimits(roots, firefall, active)
    history_layers = roots[roots.index(firefall):]
    check_resettlement(world, defs, active, population, geo)
    check_profiles(history_layers, active, defs)
    check_institutions(roots, world, active, coastal_countries, limits, geo, frontiers)
    check_relations(history_layers, active)
    check_enclave_land(world, base, defs, geo, population, roots[roots.index(firefall):])
    check_enclave_assets(roots)
    check_migration(roots, history_layers)
    check_fleets(world, defs, geo, roots, limits, histories)
    check_economy(world, base, defs, active, geo, limits, roots)
    if args.load_order:
        check_playset(args, roots, new, active)
    else:
        check_objectives(args.compat_root, active, [ROOT / OBJECTIVES])
    keys = check_localization(new, firefall, active)
    for path in (ROOT / "common").rglob("*.txt"):
        parse(path)
    json.loads(read(ROOT / ".metadata/metadata.json"))
    print(f"PASS {len(active)} recognized, {len(new)} new; {len(quotas)} regional quotas; "
          "22/22 Tier-2, 13/13 survivors, 4/4 wilderness tags; Illinois sole split")
    print(f"PASS {len(owners)} unique provinces, xC02050=N53; {len(ports)} ports cover "
          f"{len(coastal_countries)} coastal countries; no port without a coastal holding or its regional hub; "
          f"0 unmatched decentralized homelands, {len(active - islands)} mainland/frontier countries checked")
    print(f"PASS {len(spec.REMOVE)} named culture cleanup entries; population floors/caps, 3 regional pools, "
          f"6 survivor garrisons; {keys} bilingual BOM keys; script structure and metadata")


if __name__ == "__main__":
    main()
