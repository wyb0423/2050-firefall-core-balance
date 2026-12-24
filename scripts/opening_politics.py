"""Postwar institutions. Resolve a single initial law per group, before play begins."""
from collections import defaultdict
from pathlib import Path

import opening_spec as spec
from opening_economy import level
from opening_world import layered_files, read
from pdx_script import entries, mapping, merged, parse, parse_text

ISLAND_HISTORY = Path("common/history/countries/zzzindianoceanterritory.txt")
LAWS = Path("common/scripted_effects/zzzz_ffpa_opening_laws.txt")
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
# Ports rely on merchant assemblies. For other towns, keep the local political
# tradition of the old profile, subject to the constraints of the actual district.
TOWN = ("W1", "W2", "W1", "W7", "W2", "W3", "W5", "W4", "W6", "W3", "W6")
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


def town_profile(tag, inherited, pop, port):
    if port or tag == spec.ISLAND:
        return "W2-C"
    if tag.endswith(("FARM", "WOOD")) and pop < 400_000:
        return "W8-C"
    code = TOWN[int(inherited[-2:])]
    if code in ("W4", "W5") and not tag.endswith(("CITY", "MINE")):
        code = "W1"
    return code + "-C"


def legislation(profile, new_world, garrison):
    """W3 lacks political agitation. No initial factory councils or forced revolution."""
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
        farms = "homesteading" if new_world else "peasant_proprietorship"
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
    # The militia law supports just five regular battalions per state.
    army = "national_militia"
    if enclave or profile in ("W3", "W3-civil", "W4"):
        army = "professional_army"
    elif p == "W8" or (city and p == "W6") or garrison > 5:
        army = "peasant_levies" if city or p in ("W6", "W7", "W8") else "professional_army"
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


def roster_table(roots, roster):
    """Keep the explicit choices reviewable without expanding scripted effects by hand."""
    db = merged(roots, "laws")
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
    geo_regions = {k: mapping(v) for path in layered_files(roots, "common/geographic_regions")
                   for k, _, v in entries(parse(path)) if k in ("geographic_region_new_world", "geographic_region_old_world")}
    new_world = set(geo_regions["geographic_region_new_world"]["strategic_regions"])
    old_world = set(geo_regions["geographic_region_old_world"]["strategic_regions"])
    assert not new_world & old_world
    legacy = mapping(parse(ff / "common/scripted_effects/tff_country_laws.txt"))
    added = {k[2:]: b for k, _, b in entries(mapping(parse_text(extra, "new histories"))["COUNTRIES"])}
    branches = defaultdict(lambda: defaultdict(list))
    presets = {}
    roster = {}
    coastal = {t for s, holdings in world.lands.items() for t, land in holdings.items()
               if t in active and geo.has_sea_coast(s, land)}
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
        rows = world.buildings[state, tag]
        garrison = sum(level(b, state, tag) for b in rows if mapping(b)["building"] == '"building_barrack"')
        profile = PRINCIPAL.get(tag)
        if not profile:
            pop = sum(world.pops[state, tag].values())
            port = any(mapping(b)["building"] == '"building_port"' for b in rows)
            profile = town_profile(tag, original_key, pop, port)
        region = "sr:region_" + geo.region[state]
        assert region in new_world | old_world, (tag, region)
        chosen = legislation(profile, region in new_world, garrison)
        if tag not in coastal:
            chosen = tuple(k for k in chosen if k not in {"law_professional_navy", "law_merchant_navy"})
        roster[tag] = profile, state, chosen
        label = profile.lower().replace("-", "_")
        for key in ("homesteading", "professional_army", "peasant_levies"):
            if "law_" + key in chosen:
                label += "_" + key
        if tag not in coastal:
            label += "_inland"
        effect = "ffpa_opening_" + label
        assert presets.setdefault(effect, chosen) == chosen
        branches[original_key][effect].append(tag)

    # Firefall calls each old effect exactly once in country history. Dispatch by
    # country definition there, keeping the original body for non-roster callers.
    lines = ["# Generated by generate_opening_rebalance.py. Do not edit by hand."]
    for name, laws in sorted(presets.items()):
        lines.extend(["", name + " = {", *["\tactivate_law = law_type:" + law for law in laws], "}"])
    for key, groups in sorted(branches.items()):
        lines += ["", "REPLACE:" + key + " = {"]
        for i, (effect, tags) in enumerate(sorted(groups.items())):
            lines += ["\t" + ("else_if" if i else "if") + " = {", "\t\tlimit = {", "\t\t\tOR = {"]
            lines.extend("\t\t\t\tcountry_definition = cd:" + t for t in tags)
            lines += ["\t\t\t}", "\t\t}", "\t\t" + effect + " = yes", "\t}"]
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
    return {ROSTER: roster_table(roots, roster),
            LAWS: ("\n".join(lines) + "\n").encode("utf-8-sig"),
            ISLAND_HISTORY: island.encode("utf-8-sig"),
            DIPLOMACY: ("\n".join(relations + ["}", ""])).encode("utf-8-sig")}
