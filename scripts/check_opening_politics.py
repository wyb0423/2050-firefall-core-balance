"""Opening roster, population ledger, political history and diplomatic regression tests."""
from collections import Counter, defaultdict
from csv import DictReader
from hashlib import sha256
import re

import opening_spec as spec
from opening_economy import level
from opening_politics import CIVIC, DIPLOMACY, LAWS, PRINCIPAL, ROSTER
from opening_world import layered_files, read
from pdx_script import ROOT, entries, mapping, merged, parse


# Order of activate_law in the uncompressed profiles at e1ff5aa.
# Pin it independently of the generator because on_activate can read other laws.
ACTIVATION_ORDER = """
    governance_principles distribution_of_power bureaucracy economic_system trade_policy taxation
    citizenship migration church_and_state land_reform education_system health_system policing
    army_model rights_of_women free_speech labor_rights childrens_rights slavery internal_security
    labour_associations navy_model welfare colonization
""".split()


def check_resettlement(world, defs, active, population, geo):
    # P0 (719e27e), including Alaska. Preserve the other 227 tags and every
    # culture/religion/occupation total, even if the headcount happens to match.
    preserved = sorted(active - {"ZZZRHONE", "ZZZURAL"})
    categories = sum(world.pops.values(), Counter())
    assert sha256(repr(preserved).encode()).hexdigest() == (
        "e5783c78c44b6ecbf414cb852719e7bc25a5ec6fdb6581e5190b3f4c7de8b5b1")
    assert sha256(repr(sorted(categories.items())).encode()).hexdigest() == (
        "ec46e5a21b0d1a2f4da7273eb61fe9fa6447a39cfb151360458a01ec587071b3")
    assert sum(population.values()) == 585_642_492
    assert sum(population[t] for t in active) == 276_235_286
    assert spec.PARIS not in active and population["N83"] == 841_168
    assert defs["N83"]["country_type"] == "decentralized"
    assert defs["N83"]["capital"] == "STATE_ILE_DE_FRANCE"
    assert defs["L74"]["capital"] == "STATE_UFA" and world.lands["STATE_UFA"]["L74"]
    assert not world.buildings.get(("STATE_ILE_DE_FRANCE", "N83"))
    for tag, culture in spec.PRIMARY.items():
        assert culture in defs[tag]["cultures"], tag
    for tag, state, hub, count, buildings in (
        ("N83", "STATE_ILE_DE_FRANCE", "x906000", 841_168, {}),
        ("ZZZRHONE", "STATE_RHONE", "xB04060", 2_500_000,
         {"government_administration": 8, "paper_mill": 5, "barrack": 20}),
        ("ZZZURAL", "STATE_URAL", "x79430B", 2_100_000,
         {"government_administration": 4, "paper_mill": 5, "barrack": 8}),
        (spec.ISLAND, "STATE_INDIAN_OCEAN_TERRITORY", "xD690E0", 250_704,
         {"port": 1, "trade_center": 1}),
    ):
        assert defs[tag]["capital"] == state and geo.hubs[state]["city"] == hub
        assert world.lands[state] == {tag: geo.provinces[state]} and population[tag] == count
        actual = Counter()
        for body in world.buildings.get((state, tag), []):
            actual[mapping(body)["building"].strip('"').removeprefix("building_")] += level(body, state, tag)
        assert all(actual[b] == n for b, n in buildings.items()), (tag, actual)
    assert defs["ZZZRHONE"]["cultures"] == ["french"] and defs["ZZZURAL"]["cultures"] == ["russian"]
    # Decentralized populations before evacuation. Check every holding rather
    # than accepting an equal global total taken from a different part of Russia.
    donors = {
        "CHUVASHIA": {"K97": 270625, "K98": 24208, "K99": 8069}, "INGRIA": {"K79": 400757},
        "KAZAN": {"L24": 306636}, "KURSK": {"K62": 522701}, "MOSCOW": {"L66": 398030},
        "PERM": {"M61": 185269}, "RYAZAN": {"M00": 630215}, "SAMARA": {"L24": 817657},
        "TAMBOV": {"L59": 221073}, "TARTARIA": {"L59": 248033}, "TVER": {"N54": 158811, "N55": 20714},
        "VYATKA": {"L75": 128598},
    }
    pool = sum(sum(row.values()) for row in donors.values())
    moved = 0
    for state, row in donors.items():
        for tag, before in row.items():
            assert tag not in active and defs[tag]["country_type"] == "decentralized"
            delta = before - sum(world.pops["STATE_" + state, tag].values())
            assert abs(delta * pool - 1_843_867 * before) < pool, (state, tag, delta)
            moved += delta
    assert moved == 1_843_867
    assert population["ZZZRHONE"] - 591_168 == 2_750_000 - population["N83"] == 1_908_832
    print(f"PASS 227 continuing tags, 585642492 people in {len(categories)} population categories; "
          "Rhône 2500000, Île-de-France 841168, Urals 2100000 from 15 proportional contributions")


def check_profiles(roots, active, defs):
    rows = defaultdict(list)
    for path in layered_files(roots, "common/history/countries"):
        for key, _, body in entries(mapping(parse(path))["COUNTRIES"]):
            tag = key.removeprefix("c:")
            if tag in active:
                rows[tag].extend(entries(body))
    assert rows.keys() == active
    # The historic effect remains the sole point at which laws are applied.
    roster = Counter(re.findall(r"country_definition = cd:(\w+)", read(ROOT / LAWS)))
    assert roster == Counter(active)
    types = Counter()
    for tag, row in rows.items():
        role = "survivor" if tag in spec.SURVIVORS else "state_regime" if tag in PRINCIPAL else "city_state"
        types[role] += 1
        if role != "survivor":
            assert defs[tag]["tier"] == ("principality" if role == "state_regime" else "city_state"), tag
            assert [k for k, _, v in row if k.startswith("tff_tech_") and v == "yes"] == ["tff_tech_low"]
        assert len([k for k, _, v in row if k.startswith("tff_laws_") and v == "yes"]) == 1
        grants = [mapping(b) for k, _, b in row if k == "add_modifier" and mapping(b)["name"].startswith("tff_startup_")]
        assert len(grants) == 3 and {m["name"] for m in grants} == {
            "tff_startup_colonization", "tff_startup_income_" + role, "tff_startup_construction_" + role}, tag
        assert all(m["years"] == "100" and m["is_decaying"] == "yes" for m in grants)
    assert types == {"survivor": 13, "state_regime": 20, "city_state": 196}, types


def check_transitions(choices, world):
    """Undo only the five geography fixes before verifying both frozen rosters."""
    p2 = {tag: row.copy() for tag, row in choices.items()}
    for tag in spec.ISLAND_RESETTLEMENT:
        assert p2[tag]["colonization"] == "colonial_resettlement", tag
        p2[tag]["colonization"] = "frontier_colonization"
    assert p2["ZZZVRYSTAATWOOD"]["land_reform"] == "homesteading"
    p2["ZZZVRYSTAATWOOD"]["land_reform"] = "peasant_proprietorship"
    replacements = {
        "ffpa_emergency_rationing": ("economic_system", "interventionism", 20),
        "ffpa_provisional_council": ("distribution_of_power", "oligarchy", 13),
        "ffpa_in_kind_requisition": ("taxation", "land_based_taxation", 10),
        "ffpa_provisional_tenure": ("land_reform", "tenant_farmers", 19),
        "ffpa_local_defense_corps": ("army_model", "peasant_levies", 14),
        "ffpa_primary_care_clinics": ("health_system", "no_health_system", 19),
    }
    p1, revised = {}, {}
    for tag, row in p2.items():
        restored = row.copy()
        for group, name in row.items():
            if name not in replacements:
                continue
            expected, previous, _ = replacements[name]
            assert group == expected and tag not in revised, (tag, group, name)
            restored[group] = previous
            revised[tag] = name
        p1[tag] = restored
    assert Counter(revised.values()) == {law: n for law, (_, _, n) in replacements.items()}
    assert revised.keys() & PRINCIPAL.keys() == {
        "ZZZSYRIA", "ZZZRHONE", "ZZZEASTGALICIA", "ZZZWESTKARELIA", "ZZZEASTERNSERBIA"}
    assert sum(sum(p.values()) for (_, t), p in world.pops.items() if t in revised) == 104_818_025

    # Fingerprint the approved tag-to-law sets independently of line endings
    # and column order. A swap between two countries can preserve every total.
    for phase, roster, digest in (
        ("P1", p1, "8ca48d3b52ebf28a1d3a763219a739dc1192695ff8a9312f564e6d7140e3fa73"),
        ("P2", p2, "72889b6437f1b74c12be6783764569a312bcc73eb97e659870b01077ca634810"),
    ):
        policy = "\n".join(tag + " " + " ".join(sorted(row.values())) for tag, row in sorted(roster.items()))
        assert sha256(policy.encode()).hexdigest() == digest, (phase, "review the per-country law changes")
    print("PASS P1 baseline restored from P2: 95 single-law changes, 5 regimes + 90 cities, 104818025 people")


def check_opening_colonial_laws(roots, db):
    # Later settlement policies are optional. Core itself must preserve Firefall's law.
    key = "law_colonial_exploitation"
    index = roots.index(ROOT)
    before = merged(roots[:index], "laws", {key})[key]
    assert merged(roots[:index + 1], "laws", {key})[key] == before, "Core changed Colonial Exploitation"
    for law in ("law_frontier_colonization", "law_colonial_resettlement"):
        assert db[law]["institution"] == "institution_colonial_affairs"
        assert db[law]["unlocking_technologies"] == ["colonization"]
        assert mapping(db[law]["modifier"])["state_migration_pull_unincorporated_mult"] == "0.5"


def check_institutions(roots, world, active, coastal, limits, geo, frontiers):
    db = merged(roots, "laws")
    check_opening_colonial_laws(roots, db)
    rows = list(DictReader(read(ROOT / ROSTER).splitlines(), delimiter="\t"))
    assert Counter(row["tag"] for row in rows) == Counter(active)
    capitals = {r["tag"]: r["capital"] for r in rows}
    choices = {}
    for row in rows:
        tag = row.pop("tag")
        assert tag in world.lands[row.pop("capital")]
        profile = row.pop("profile")
        if tag in PRINCIPAL:
            assert profile == PRINCIPAL[tag], (tag, profile)
        else:
            assert re.fullmatch(r"W[1-8]-C", profile), (tag, profile)
        assert row["governance_principles"] == CIVIC[profile[:2]].split()[0], (tag, profile)
        choices[tag] = row
        expected_order = ["law_" + row[g] for g in ACTIVATION_ORDER if g != "navy_model" or tag in coastal]
        actual_order = list(limits.activations[tag].values())
        assert actual_order == expected_order, (tag, "opening activation order", actual_order, expected_order)
        explicit = {"law_" + value for value in row.values() if value != "-"}
        assert explicit | {db[k]["parent"] for k in explicit if "parent" in db[k]} == limits.laws[tag], tag
        for group, name in row.items():
            if name != "-":
                assert db["law_" + name]["group"] == "lawgroup_" + group, (tag, name)
    check_transitions(choices, world)
    assert sum(value != "-" for row in choices.values() for value in row.values()) == 5378
    assert {t for t in active - spec.SURVIVORS if not frontiers[t]} == spec.ISLAND_RESETTLEMENT
    regions = merged(roots, "geographic_regions", {"geographic_region_old_world", "geographic_region_new_world"})
    for tag, row in choices.items():
        land = row["land_reform"]
        if land in {"homesteading", "peasant_proprietorship"}:
            region = "geographic_region_new_world" if land == "homesteading" else "geographic_region_old_world"
            assert "sr:region_" + geo.region[capitals[tag]] in regions[region]["strategic_regions"], (tag, land)
    print("PASS 5378 laws in activation order, four island resettlement starts, capital regions and opening colonial institutions")
    for key, expected in (
        ("governance_principles", dict(presidential_republic=99, monarchy=50, theocracy=25,
                                       parliamentary_republic=21, corporate_state=18, council_republic=16)),
        ("distribution_of_power", dict(oligarchy=90, ffpa_provisional_council=13, autocracy=78, technocracy=29,
                                       single_party_state=12, wealth_voting=4, landed_voting=3)),
        ("economic_system", dict(interventionism=158, ffpa_emergency_rationing=20, laissez_faire=18, traditionalism=14,
                                 command_economy=12, agrarianism=7)),
        ("taxation", dict(land_based_taxation=120, per_capita_based_taxation=92,
                          proportional_taxation=7, ffpa_in_kind_requisition=10)),
        ("colonization", dict(frontier_colonization=212, colonial_resettlement=17)),
        ("land_reform", dict(tenant_farmers=142, peasant_proprietorship=38, homesteading=27,
                             commercialized_agriculture=3, ffpa_provisional_tenure=19)),
        ("army_model", dict(peasant_levies=100, national_militia=86, professional_army=29,
                            ffpa_local_defense_corps=14)),
        ("health_system", dict(no_health_system=182, charitable_health_system=28, ffpa_primary_care_clinics=19)),
    ):
        actual = Counter(row[key] for row in choices.values())
        assert actual == expected, (key, actual)
    franchise = {t for t, row in choices.items() if row["distribution_of_power"].endswith("_voting")}
    assert franchise == {"WTS", "WIS", "WFI", spec.ISLAND, "ZZZQUEENSLAND", "ZZZDELVIDEK", "ZZZILLINOISWOOD"}
    assert {t for t in franchise if choices[t]["governance_principles"] != "parliamentary_republic"} == {"ZZZILLINOISWOOD"}
    banned = {"law_" + k for k in """data_privacy_basic uranium_civil_usage national_electric_system
        modern_national_electric_system universal_suffrage census_voting factory_councils
        graduated_taxation public_health_insurance state_atheism""".split()}
    counts = Counter()
    disabled = set()
    corps = Counter()
    for tag in active:
        laws = limits.laws[tag]
        counts.update(laws)
        assert not banned & laws, (tag, banned & laws)
        groups = {db[k]["group"]: k for k in laws}
        assert len(groups) == 23 + (tag in coastal), (tag, groups)
        colony = ("law_colonial_resettlement" if tag in spec.SURVIVORS | spec.ISLAND_RESETTLEMENT
                  else "law_frontier_colonization")
        assert groups["lawgroup_colonization"] == colony, tag
        navy = "law_professional_navy" if tag in spec.SURVIVORS else "law_merchant_navy"
        assert groups.get("lawgroup_navy_model") == (navy if tag in coastal else None), tag
        economy = groups["lawgroup_economic_system"]
        modifiers = mapping(db[economy]["modifier"])
        pool_disabled = modifiers.get("country_disable_investment_pool_bool") == "yes"
        assert pool_disabled == (economy == "law_command_economy"), (tag, economy)
        buildings = world.buildings[capitals[tag], tag]
        levels = Counter()
        for building in buildings:
            levels[mapping(building)["building"].strip('"')] += level(building, capitals[tag], tag)
        if pool_disabled:
            disabled.add(tag)
            assert levels["building_government_administration"] >= 3, tag
            assert laws & {"law_proportional_taxation", "law_per_capita_based_taxation"}, tag
        else:
            share = float(modifiers["country_private_construction_allocation_mult"])
            assert share > 0, (tag, economy)
            if economy == "law_ffpa_emergency_rationing":
                assert share == 0.35 and levels["building_government_administration"] >= 2, tag
                assert levels["building_barrack"] >= 4, tag
            if economy == "law_laissez_faire":
                assert share == 0.75 and modifiers["country_force_privatization_bool"] == "yes", tag
                assert levels["building_trade_center"] and levels["building_port"], tag
            if economy == "law_agrarianism":
                assert tag.endswith("FARM") and levels["building_barrack"] == 1, tag
                assert levels["building_logging_camp"] and not (levels["building_coal_mine"] or levels["building_iron_mine"]), tag
                assert {"law_land_based_taxation", "law_restricted_child_labor"} <= laws, tag
        if tag not in spec.CORE:
            assert not laws & {"law_proportional_taxation", "law_commercialized_agriculture"}, tag
        if "law_ffpa_provisional_council" in laws:
            assert {"law_presidential_republic", "law_interventionism"} <= laws, tag
        if "law_ffpa_in_kind_requisition" in laws:
            assert levels["building_government_administration"] == 1 and not levels["building_port"], tag
            assert economy == "law_interventionism", tag
        if "law_ffpa_local_defense_corps" in laws:
            assert sum(tag in owners for owners in world.lands.values()) == 1, tag
            corps[levels["building_barrack"]] += 1
        if tag not in PRINCIPAL:
            assert "law_no_home_affairs" in laws, tag
            if "law_ffpa_primary_care_clinics" in laws:
                assert levels["building_government_administration"] >= 2, tag
            else:
                assert "law_no_health_system" in laws, tag
            assert "law_public_schools" not in laws
            if "law_traditionalism" in laws:
                population = sum(sum(c.values()) for (_, owner), c in world.pops.items() if owner == tag)
                assert tag not in coastal and tag.endswith(("FARM", "WOOD")) and population < 400_000, tag
        if "law_council_republic" in laws:
            assert "law_right_to_associate" in laws, tag
            expected = "law_interventionism"
            if tag in {"WPT", "ZZZSICHUANCITY", "ZZZZHILIWOOD"}:
                expected = "law_command_economy"
            elif tag in {"ZZZANNAMFARM", "ZZZRYAZANFARM", "ZZZSANTIAGOWOOD"}:
                expected = "law_ffpa_emergency_rationing"
            assert economy == expected, tag
        if "law_corporate_state" in laws:
            assert "law_corporatized_unions" in laws, tag
    for (state, tag), buildings in world.buildings.items():
        if tag in active:
            military, = [k for k in limits.laws[tag] if db[k]["group"] == "lawgroup_army_model"]
            cap = int(mapping(db[military]["modifier"])["state_building_barrack_max_level_add"])
            actual = sum(level(b, state, tag) for b in buildings if mapping(b)["building"] == '"building_barrack"')
            assert actual <= cap, (tag, state, actual, cap)
    assert corps == {1: 4, 2: 5, 3: 2, 4: 2, 5: 1}, corps
    assert db["law_ffpa_primary_care_clinics"]["institution"] == "institution_health_system"
    assert counts["law_traditionalism"] * 100 <= 15 * len(active)
    assert len(disabled) == counts["law_command_economy"] == 12
    assert len(spec.LAW_TECH_EXCEPTIONS) == 21 and len({t for t, _, _ in spec.LAW_TECH_EXCEPTIONS}) == 18
    assert {"law_council_republic", "law_oligarchy"} <= limits.laws["ZZZCONNECTICUT"]
    assert {"law_council_republic", "law_single_party_state"} <= limits.laws["WPT"]
    assert {"law_parliamentary_republic", "law_wealth_voting", "law_mercantilism"} <= limits.laws[spec.ISLAND]
    assert {"law_religious_schools", "law_local_police"} <= limits.laws["ZZZBUENOSAIRES"]
    assert "law_corporatized_unions" in limits.laws["ZZZSOUTHERNMANCHURIA"]
    print(f"PASS 13/20/196 startup packages, {len(active)} law sets, "
          f"{len(active) - len(disabled)} private pools and {len(disabled)} disabled, 21 explicit tech exceptions, "
          f"{counts['law_traditionalism']} traditionalist, {counts['law_council_republic']} council republics; "
          "FFCS laws, naval visibility and barracks limits")


def check_relations(roots, active):
    assert layered_files(roots, "common/history/diplomacy") == [ROOT / DIPLOMACY]
    actual = []
    for key, op, row in entries(mapping(parse(ROOT / DIPLOMACY))["DIPLOMACY"]):
        assert key.startswith("c:") and op == "?="
        for command, operator, body in entries(row):
            assert (command, operator) == ("set_relations", "=")
            target, value = entries(body)
            assert target[:2] == ("country", "=") and target[2].startswith("c:") and value[:2] == ("value", "=")
            a, b = key[2:], target[2][2:]
            assert a != b and {a, b} <= active
            actual.append((a, b, int(value[2])))
    assert sorted(actual) == sorted(spec.RELATIONS)
    assert len({frozenset((a, b)) for a, b, _ in actual}) == len(actual) == 10
    assert sorted(v for _, _, v in actual) == [-35, -30, -25, -25, -25, -20, -20, -20, -15, 15]
    print("PASS 10 unique bilateral relations, no other diplomatic history")
