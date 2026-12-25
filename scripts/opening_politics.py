"""Postwar institutions. Resolve a single initial law per group, before play begins."""
from collections import defaultdict
from csv import DictReader
from pathlib import Path

import opening_spec as spec
from opening_world import read
from pdx_script import ROOT, entries, mapping, merged, parse, parse_text

ISLAND_HISTORY = Path("common/history/countries/zzzindianoceanterritory.txt")
LAWS = Path("common/scripted_effects/zzzz_ffpa_opening_laws.txt")
CLINICS = Path("common/history/countries/zzzzzz_ffpa_opening_clinics.txt")
DIPLOMACY = Path("common/history/diplomacy/zzzz_ffpa_opening_relations.txt")
ROSTER = Path("docs/opening_roster.tsv")
REGIMES = {
    "W1": "RHONE WESTKARELIA EASTGALICIA",
    "W2": "YANGHO DELVIDEK ALEPPO QUEENSLAND",
    "W3": "GEORGIA URAL SYRIA",
    "W3-civil": "BUENOSAIRES",
    "W4": "SOUTHERNMANCHURIA",
    "W5": "CONNECTICUT",
    "W6": "UPPERANDALUSIA EASTERNSERBIA SYRDARYA BUNDELKHAND",
    "W7": "WESTGALICIA CHAD",
    "W8": "EASTANGOLA",
}
ENCLAVES = {
    "E1": "WNZ", "E2": "WHY WWA WAK", "E3": "WTS WIS", "E4": "WUY", "E5": "WPT",
    "E1-L": "WPX", "E2-L": "WMN WMG WGL", "E3-L": "WFI",
}
PRINCIPAL = {"ZZZ" + name: p for p, row in REGIMES.items() for name in row.split()}
PRINCIPAL.update({tag: p for p, row in ENCLAVES.items() for tag in row.split()})
CHOICES = Path("scripts/opening_law_choices.tsv")
# These are baseline laws for the published template effects. Country choices
# always set their own franchise and economy before any law is activated.
CIVIC = {
    "W1": "presidential_republic oligarchy",
    "W2": "parliamentary_republic wealth_voting",
    "W3": "presidential_republic autocracy",
    "W4": "corporate_state oligarchy",
    "W5": "council_republic oligarchy",
    "W6": "monarchy autocracy",
    "W7": "theocracy oligarchy",
    "W8": "monarchy autocracy",
    "E1": "presidential_republic single_party_state",
    "E2": "presidential_republic technocracy",
    "E3": "parliamentary_republic census_voting",
    "E4": "theocracy oligarchy",
    "E5": "council_republic single_party_state",
}


def legislation(profile, *, homesteading=False, army=None):
    """Build a template before applying explicit country choices."""
    p = profile[:2]
    city, junior, enclave = profile.endswith("-C"), profile.endswith("-L"), p.startswith("E")
    governance, franchise = CIVIC[p].split()
    if profile == "E3-L":
        franchise = "wealth_voting"
    economic = {"W6": "agrarianism", "W7": "agrarianism", "W8": "traditionalism"}.get(p, "interventionism")
    trade = ("free_trade" if profile == "E3" else "mercantilism"
             if p in ("W2", "W6", "W7", "W8", "E3", "E4") else "protectionism")
    tax = ("proportional" if enclave and not junior and p != "E4" else
           "land_based" if p in ("W6", "W7", "W8") or (city and p != "W2") else "per_capita_based")
    church = ("state_religion" if p in ("W6", "W7", "W8", "E4") else
              "total_separation" if p in ("W5", "E1", "E2", "E5") else "freedom_of_conscience")
    farms = "tenant_farmers"
    if p in ("W2", "W5", "E3", "E5"):
        farms = "homesteading" if homesteading else "peasant_proprietorship"
    if profile == "E2":
        farms = "commercialized_agriculture"
    school = "no_schools"
    if p in ("W6", "W7", "E4") or profile == "W3-civil":
        school = "religious_schools"
    elif not city and p in ("W2", "E3"):
        school = "private_schools"
    elif not city and (enclave or p in ("W4", "W5")):
        school = "public_schools"
    health = "no_health_system" if city or p in ("W3", "W8") else "charitable_health_system"
    police = "local_police"
    if p == "W8" or (city and p == "W1"):
        police = "no_police"
    elif p == "E1":
        police = "militarized_police"
    elif not city and profile != "W3-civil" and p in ("W3", "W4", "E2", "E3", "E5"):
        police = "dedicated_police"
    security = "national_guard" if p in ("E1", "E2", "E4") or profile in ("W3", "W4", "E5") else "no_home_affairs"
    if army is None:
        army = ("professional_army" if enclave or profile in ("W3", "W3-civil", "W4") else
                "peasant_levies" if p == "W8" or profile == "W6-C" else "national_militia")
    speech = ("right_of_assembly" if p in ("W2", "E3") else
              "outlawed_dissent" if p == "E1" else "censorship")
    association = {"W4": "corporatized_unions", "W5": "right_to_associate",
                   "E5": "right_to_associate", "E3": "right_to_associate"}.get(p, "combination_acts")
    return tuple("law_" + name for name in (
        governance, franchise, "appointed_bureaucrats", economic, trade, tax + "_taxation",
        "cultural_exclusion" if p in ("W2", "W5", "E2", "E3", "E5") else "national_supremacy",
        "closed_borders" if p == "E1" else "migration_controls", church, farms, school, health,
        police, army, "women_own_property", speech,
        "regulatory_bodies" if p in ("W5", "E5") else "no_workers_rights",
        "restricted_child_labor", "slavery_banned", security, association,
        "professional_navy" if enclave else "merchant_navy", "no_social_security",
        "colonial_resettlement" if enclave else "frontier_colonization",
    ))


def template_effects():
    """Preserve the existing scripted effect interface, including unused variants."""
    labels = """
    e1_l_professional_army e1_professional_army e2_l_professional_army e2_l_professional_army_inland
    e2_professional_army e3_homesteading_professional_army e3_l_homesteading_professional_army
    e3_professional_army e4_professional_army e5_homesteading_professional_army w1 w1_c_inland
    w1_c_peasant_levies_inland w1_inland w1_professional_army_inland w2_c w2_c_homesteading
    w2_c_homesteading_inland w2_c_homesteading_peasant_levies w2_c_homesteading_peasant_levies_inland
    w2_c_inland w2_c_peasant_levies w2_c_peasant_levies_inland w2_homesteading_professional_army
    w2_inland w2_professional_army w3_c_inland w3_c_peasant_levies_inland w3_civil_professional_army
    w3_professional_army w3_professional_army_inland w4_c_inland w4_professional_army_inland w5_c_inland
    w5_c_peasant_levies_inland w5_homesteading_professional_army w6 w6_c_peasant_levies_inland w6_inland
    w6_peasant_levies_inland w7_c_inland w7_c_peasant_levies_inland w7_inland w7_peasant_levies_inland
    w8_c_peasant_levies_inland w8_peasant_levies_inland
    """.split()
    presets = {}
    for label in labels:
        parts = label.split("_")
        variant = {"civil": "-civil", "c": "-C", "l": "-L"}.get(parts[1], "") if len(parts) > 1 else ""
        army = next((k for k in ("professional_army", "peasant_levies") if k in label), "national_militia")
        laws = legislation(parts[0].upper() + variant, homesteading="homesteading" in parts, army=army)
        if label.endswith("_inland"):
            laws = tuple(k for k in laws if not k.endswith("_navy"))
        presets["ffpa_opening_" + label] = laws
    return presets


def country_choices(active, coastal, db):
    """Replace template slots in memory. Never activate a base law then switch it."""
    source = DictReader(read(ROOT / CHOICES).splitlines(), delimiter="\t")
    assert source.fieldnames == ["tag", "profile", "distribution_of_power", "economic_system", "overrides"]
    rows = list(source)
    assert len(rows) == len(active) and {r["tag"] for r in rows} == active, "opening law roster mismatch"
    choices = {}
    for row in rows:
        tag, profile = row["tag"], row["profile"]
        if tag in PRINCIPAL:
            assert profile == PRINCIPAL[tag], (tag, profile)
        else:
            assert profile in {f"W{n}-C" for n in range(1, 9)}, (tag, profile)
        template = legislation(profile)
        slots = {db[k]["group"]: k for k in template}
        assert len(slots) == len(template)
        locked = {"lawgroup_governance_principles", "lawgroup_navy_model", "lawgroup_colonization"}
        if tag in spec.ISLAND_RESETTLEMENT:
            assert tag in coastal and "colonial_resettlement" in row["overrides"].split(), tag
            locked.remove("lawgroup_colonization")
        for group in ("distribution_of_power", "economic_system"):
            law = "law_" + row[group]
            key = "lawgroup_" + group
            assert db[law]["group"] == key, (tag, law)
            slots[key] = law
            locked.add(key)
        if row["overrides"] != "-":
            for name in row["overrides"].split():
                law = "law_" + name
                key = db[law]["group"]
                assert key in slots and key not in locked, (tag, key, law)
                assert slots[key] != law, (tag, "redundant override", law)
                slots[key] = law
                locked.add(key)
        if tag not in coastal:
            del slots["lawgroup_navy_model"]
        choices[tag] = profile, tuple(slots.values())
    return choices


def roster_table(db, roster):
    """Keep the explicit choices reviewable without expanding scripted effects by hand."""
    columns = ["governance_principles", "distribution_of_power", "economic_system", "taxation"]
    rows = []
    for tag, (profile, state, laws) in roster.items():
        by_group = {db[law]["group"].removeprefix("lawgroup_"): law.removeprefix("law_") for law in laws}
        assert len(laws) == len(by_group)
        rows.append((tag, profile, state, by_group))
    columns += sorted(set.union(*(set(row[3]) for row in rows)) - set(columns))
    lines = ["\t".join(["tag", "profile", "capital", *columns])]
    for tag, profile, state, by_group in rows:
        lines.append("\t".join([tag, profile, state, *(by_group.get(k, "-") for k in columns)]))
    return ("\n".join(lines) + "\n").encode()


def political_files(roots, ff, world, defs, geo, active, extra):
    # Shadow only Port Louis' history. Its country ID and tech grant stay intact.
    original = read(ff / ISLAND_HISTORY)
    assert original.count("_state_regime") == 2
    island = original.replace("_state_regime", "_city_state")
    legacy = mapping(parse(ff / "common/scripted_effects/tff_country_laws.txt"))
    added = {k[2:]: b for k, _, b in entries(mapping(parse_text(extra, "new histories"))["COUNTRIES"])}
    branches = defaultdict(lambda: defaultdict(list))
    presets = template_effects()
    names = {laws: name for name, laws in presets.items()}
    roster = {}
    coastal = {t for s, holdings in world.lands.items() for t, land in holdings.items()
               if t in active and geo.has_sea_coast(s, land)}
    db = merged(roots, "laws")
    choices = country_choices(active, coastal, db)
    used_presets = {}
    for tag in sorted(active):
        state = defs[tag]["capital"]
        history = added.get(tag, [])
        if not history or tag in spec.SURVIVORS - {"WWA"}:
            path = ff / "common/history/countries" / (tag.lower() + ".txt")
            country, = entries(mapping(parse(path))["COUNTRIES"])
            assert country[0] == "c:" + tag
            history = country[2]
        original_key, = [k for k, _, v in entries(history) if k.startswith("tff_laws_") and v == "yes"]
        assert original_key in legacy
        profile, chosen = choices[tag]
        roster[tag] = profile, state, chosen
        # Identical sets share an effect. Emit only referenced sets and keep
        # a single activate_law per lawgroup via non-overlapping helpers.
        effect = names.setdefault(chosen, "ffpa_opening_laws_" + tag.lower())
        previous = used_presets.setdefault(effect, chosen)
        assert previous == chosen, effect
        branches[original_key][effect].append(tag)

    def slot_map(laws):
        by_group = {db[law]["group"]: law for law in laws}
        assert len(by_group) == len(laws)
        return by_group

    fixed_laws = ("law_slavery_banned", "law_no_social_security")
    fixed_groups = {db[law]["group"] for law in fixed_laws}
    # Parameter numbering is independent of activation order. Keep the
    # template's original slots even for the fixed laws and the optional navy.
    template = slot_map(legislation("E1"))
    navy_group = "lawgroup_navy_model"
    inland_groups = sorted(g for g in template if g not in fixed_groups and g != navy_group)
    param_names = {g: f"L{i:02d}" for i, g in enumerate(inland_groups, 1)}
    param_names[navy_group] = "NAVY"

    def emit_helper(name, include_navy):
        body = []
        for group, law in template.items():
            if group == navy_group and not include_navy:
                continue
            value = law if group in fixed_groups else f"${param_names[group]}$"
            body.append(f"\tactivate_law = law_type:{value}")
        return [name + " = {", *body, "}"]

    # Firefall calls each old effect exactly once in country history. Dispatch by
    # country definition there, keeping the original body for non-roster callers.
    lines = ["# Generated by generate_opening_rebalance.py. Do not edit by hand.", ""]
    lines.extend(emit_helper("ffpa_opening_apply_inland", False))
    lines.append("")
    lines.extend(emit_helper("ffpa_opening_apply_coastal", True))
    lines.append("")
    for name, laws in sorted(used_presets.items()):
        slots = slot_map(laws)
        assert list(slots) == [g for g in template if g != navy_group or g in slots], name
        for fixed in fixed_laws:
            assert slots[db[fixed]["group"]] == fixed
        args = [f"{param_names[g]} = {slots[g]}" for g in inland_groups]
        if navy_group in slots:
            helper = "ffpa_opening_apply_coastal"
            args.append(f"NAVY = {slots[navy_group]}")
        else:
            helper = "ffpa_opening_apply_inland"
        lines.append(f"{name} = {{ {helper} = {{ {' '.join(args)} }} }}")
    for key, groups in sorted(branches.items()):
        lines += ["", "REPLACE:" + key + " = {"]
        for i, (effect, tags) in enumerate(sorted(groups.items())):
            kw = "else_if" if i else "if"
            cond = " ".join("country_definition = cd:" + t for t in tags)
            lines.append(f"\t{kw} = {{ limit = {{ OR = {{ {cond} }} }} {effect} = yes }}")
        lines.append("\telse = {")
        for cmd, op, arg in entries(legacy[key]):
            assert (cmd, op) == ("activate_law", "=")
            lines.append("\t\tactivate_law = " + arg)
        lines += ["\t}", "}"]

    pairs = defaultdict(list)
    for a, b, value in spec.RELATIONS:
        assert {a, b} <= active and a != b
        pairs[a].append(f"\t\tset_relations = {{ country = c:{b} value = {value} }}")
    relations = ["DIPLOMACY = {"]
    for tag, row in pairs.items():
        relations.extend([f"\tc:{tag} ?= {{", *row, "\t}"])
    # Firefall grants technology after activating laws. Refresh the cap with
    # those grants in place before investing in the health institution.
    clinics = ["COUNTRIES = {"]
    for tag, (_, _, laws) in roster.items():
        if "law_ffpa_primary_care_clinics" in laws:
            clinics.extend([
                f"\tc:{tag} ?= {{",
                "\t\tffpa_set_clinic_ceiling = yes",
                "\t\tset_institution_investment_level = {",
                "\t\t\tinstitution = institution_health_system",
                "\t\t\tlevel = 1",
                "\t\t}", "\t}",
            ])
    return {ROSTER: roster_table(db, roster),
            CLINICS: ("\n".join(clinics + ["}", ""])).encode("utf-8-sig"),
            LAWS: ("\n".join(lines) + "\n").encode("utf-8-sig"),
            ISLAND_HISTORY: island.encode("utf-8-sig"),
            DIPLOMACY: ("\n".join(relations + ["}", ""])).encode("utf-8-sig")}
