"""Validate the environment atlas, VFS, monthly work, owner changes and AI without a campaign."""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
import re

from core_icons import check_icon
from environment_replay import Replay, country, holding, region, station
from generate_environment import SOURCE, TRACKS, load, outputs
from generate_opening_rebalance import arguments
from opening_economy import economy_roots
from opening_world import History, layered_files
from pdx_script import ROOT, entries, mapping, merged, parse

HAZMAT = "b:building_ffpa_env_hazmat_station"
HYDRO = "b:building_ffpa_env_hydro_station"
PREFIX = "state_trait_ffpa_env_"
# Count, mortality, attraction, agricultural throughput, living standard, months to
# first downgrade, and months to finish at one fully staffed manual station.
TARGET = {
    "nuclear_ruins": (44, 30, -40, 0, -2, 80, 139),
    "nuclear_meltdown": (21, 30, -40, -20, -1.5, 108, 167),
    "nuclear_fallout": (65, 10, -12, 0, -.5, 59, 59),
    "petrochem_toxic_severe": (8, 22, 0, -20, 0, 84, 144),
    "petrochem_toxic": (71, 10, 0, -15, 0, 60, 60),
    "hydro_collapse": (24, 0, 0, -25, 0, 84, 180),
    "irrigation_decay": (74, 0, 0, -15, 0, 60, 96),
    "farmland_degradation": (66, 0, 0, -10, 0, 36, 36),
}


def registry(roots, catalog, rows):
    for path, data in outputs(SOURCE):
        assert path.read_bytes() == data, path
    for sub in (ROOT / "common").iterdir():
        if not sub.is_dir():
            continue
        own = list(sub.glob("ffpa_env*.txt"))
        if not own:
            continue
        visible = layered_files(roots, "common/" + sub.name)
        assert set(own) <= set(visible), sub
        keys = [k for path in own for k, _, _ in entries(parse(path)) if "ffpa_env" in k]
        assert len(keys) == len(set(keys))
        for path in visible:
            if path not in own and "ffpa_env" in path.read_text(encoding="utf-8-sig"):
                assert not set(keys).intersection(k.split(":")[-1] for k, _, _ in entries(parse(path))), path
    geo = {k.split(":")[-1] for f in layered_files(roots, "map_data/state_regions")
           for k, _, _ in entries(parse(f))}
    assert {r["key"] for r in rows} <= geo
    mods = merged(roots, "state_traits")
    assert {k for k in mods if k.startswith(PREFIX)} == {PREFIX+k for k in TARGET}
    fields = ("state_mortality_mult", "state_migration_pull_mult",
              "building_group_bg_agriculture_throughput_add", "building_group_bg_plantations_throughput_add",
              "state_standard_of_living_add")
    for name, (count, mortality, migration, agri, sol, _, _) in TARGET.items():
        trait = mods[PREFIX+name]
        dimension = catalog[name]["dimension"]
        assert sum(r[dimension] == name for r in rows) == count
        values = dict(zip(fields, [mortality/100, migration/100, agri/100, agri/100, sol]))
        assert {k: float(v) for k, v in mapping(trait["modifier"]).items()} == {k: v for k, v in values.items() if v}
        check_icon(roots, PREFIX + name, trait)
        assert sum(name in [r["dim1"], r["dim2"]] for r in rows) == count
    rules = merged(roots, "game_rules", {"ffpa_env_environment"})
    assert rules["ffpa_env_environment"] == {
        "default": "ffpa_env_enabled", "ffpa_env_enabled": [], "ffpa_env_disabled": []
    }
    messages = mapping(parse(ROOT/"common/messages/ffpa_env_messages.txt"))
    expected = {"rule_ffpa_env_environment", "rule_ffpa_env_environment_desc", *(PREFIX+k for k in TARGET)}
    expected |= {"setting_ffpa_env_" + option + suffix for option in ("enabled","disabled") for suffix in ("","_desc")}
    for track in TRACKS.values():
        for verb, style in (("eased", "feed"), ("cleared", "toast")):
            msg = f"ffpa_env_{track}_{verb}"
            row = mapping(messages[msg])
            assert row["notification_type"] == style and row["type"] == "country"
            assert any((r / row["texture"].strip('"')).is_file() for r in roots)
            expected.update(f"notification_{msg}_{suffix}" for suffix in ("name", "desc"))
    all_keys = []
    for lang in ("english", "simp_chinese"):
        keys = []
        for path in (ROOT/"localization"/lang).glob("ffpa_env*.yml"):
            assert path.read_bytes().startswith(b"\xef\xbb\xbf")
            header, *lines = path.read_text(encoding="utf-8-sig").splitlines()
            assert header == "l_" + lang + ":"
            names = []
            for line in lines:
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                match = re.fullmatch(r'\s+(\w+):\d*\s+"(.+)"\s*', line)
                assert match, (path, line)
                names.append(match[1])
            if path.name == f"ffpa_env_l_{lang}.yml":
                assert set(names) == expected
            keys.extend(names)
        assert len(set(keys)) == len(keys)
        all_keys.append(set(keys))
    assert all_keys[0] == all_keys[1]
    return len(all_keys[0])


def atlas(roots, rows):
    # The atlas lists recognized owners only. Include the other holdings from
    # the loaded map so a port and its hinterland cannot look like a whole state.
    history = History()
    for path in layered_files(roots, "common/history/states"):
        if "create_state" in path.read_text(encoding="utf-8-sig"):
            history.load(path, "states")
    tags = set().union(*history.lands.values())
    defs = merged(roots, "country_definitions", tags)
    owners = {tag: country(is_country_type=defs[tag]["country_type"]) for tag in sorted(tags)}
    assert Counter(c["is_country_type"] for c in owners.values()) == dict(recognized=229, decentralized=517)
    game = Replay(False)
    for row in rows:
        site = game.world["s:"+row["key"]] = region()
        land = history.lands[row["key"]]
        assert {k for k in land if defs[k]["country_type"] == "recognized"} == {
            who["tag"] for who in row["owners_2050_base"]
        }
        for tag in land:
            holding(site, owners[tag], tag=tag)
    game.countries = list(owners.values())
    game.fire("on_game_started_after_lobby")
    game.fire("on_monthly_pulse")
    assert not game.regions and not any(r["traits"] for r in game.world.values())
    assert not any(c["journals"] or c["orders"] for c in game.countries)
    game.enabled = True
    game.fire("on_game_started_after_lobby")
    assert sum(bool(c["journals"]) for c in game.countries) == 117
    game.fire("on_game_started_after_lobby")
    assert len(game.regions) == len(set(map(id, game.regions))) == 338
    by_role = Counter()
    split_sites = Counter()
    split_regions = set()
    for row in rows:
        site = game.world["s:"+row["key"]]
        expected = {PREFIX + row[d] for d in TRACKS if row[d]}
        assert site["traits"] == expected
        if row["polity_role"] in ("enclave", "state_regime"):
            by_role[row["polity_role"]] += 1
        for state in site["states"]:
            for dim, track in TRACKS.items():
                eligible = bool(row[dim]) and state["owner"]["is_country_type"] == "recognized"
                available = game.test(state, "ffpa_env_unstarted_"+track, "=", "yes")
                assert available == eligible, (row["key"], state["tag"], track)
                if eligible and len(site["states"]) > 1:
                    split_regions.add(row["key"])
                    split_sites[track] += 1
    assert len(split_regions) == 97 and split_sites == dict(hazmat=54, hydro=54)
    assert sum(len(r["states"]) > 1 for r in game.regions) == 104
    yantai, = owners["ZZZSHANDONGWOOD"]["states"]
    assert yantai["state_region"] is game.world["s:STATE_SHANDONG"]
    assert all(game.test(yantai, "ffpa_env_unstarted_"+track, "=", "yes") for track in TRACKS.values())
    assert by_role == dict(enclave=18, state_regime=20)
    game.fire("on_monthly_pulse")
    game.fire("on_game_started_after_lobby")
    assert game.world["ffpa_env_month_v1"] == 1
    assert all(r["ffpa_env_nuclear_ruins_v1"] == Decimal(".2") for r in game.regions
               if PREFIX+"nuclear_ruins" in r["traits"])
    assert sum(bool(c["journals"]) for c in game.countries) == 117
    # Keep the dual-hazard regression independently of the removed UI field.
    total = sum(game.value(c, "ffpa_env_journal_total") for c in game.countries)
    by_track = sum(game.value(c, f"ffpa_env_journal_{track}_total")
                   for c in game.countries for track in TRACKS.values())
    assert total == 117 and by_track - total == 11


def example(*tiers, **settings):
    game = Replay()
    game.world.update(ffpa_env_initialized_v1=True, ffpa_env_month_v1=0)
    owner = country(**settings)
    game.countries.append(owner)
    site = region()
    game.regions.append(site)
    state = holding(site, owner)
    for key in tiers:
        game.run(site, ["ffpa_env_begin_stage", "=", ["TIER", "=", key]])
    return game, site, state


def routes(catalog):
    for tier, row in catalog.items():
        track = TRACKS[row["dimension"]]
        key = HAZMAT if track == "hazmat" else HYDRO
        game, site, state = example(tier)
        state[key] = station(track)
        first, total = TARGET[tier][-2:]
        for month in range(1, total+1):
            game.fire("on_monthly_pulse")
            assert (PREFIX+tier in site["traits"]) == (month < first), (tier, month)
            assert (key in state) == bool(site["traits"]) == (month < total), (tier, month)
            if month == first and first < total:
                assert site["traits"] == {PREFIX+row["next_trait"]}
        notices = state["owner"]["notices"]
        assert notices[-1] == f"ffpa_env_{track}_cleared"
        assert len(notices) == (3 if total == 180 else 1 + int(first < total))
        for method, rate in enumerate((1, 1.3, 1.65), 1):
            for level, speed in enumerate((1, 1.6, 2), 1):
                for shortage in (False, True):
                    b = station(track, level, method, shortage=shortage)
                    actual = game.value(b, "ffpa_env_monthly_work")
                    assert abs(float(actual)-speed*rate*(.5 if shortage else 1)) < 1e-7
        # Unowned territory gets natural decay only. A reactor never seals itself.
        game, site, state = example(tier, is_country_type="decentralized")
        assert not game.test(state, "ffpa_env_can_build_"+track, "=", "yes")
        site["states"].clear()
        for month in range(1, 961):
            game.fire("on_monthly_pulse")
            expect = tier
            if tier == "nuclear_ruins" and month >= 480:
                expect = "nuclear_fallout" if month < 960 else None
            if tier == "nuclear_fallout" and month >= 480:
                expect = None
            assert site["traits"] == ({PREFIX+expect} if expect else set()), (month, tier)


def transfers():
    game, site, first = example("nuclear_meltdown", "irrigation_decay")
    second = holding(site, country())
    first[HAZMAT] = station("hazmat", 2, staff=.5)
    first[HYDRO] = station("hydro", shortage=True)
    second[HAZMAT] = station("hazmat", 3, 3)
    second[HYDRO] = station("hydro", staff=0)
    game.fire("on_monthly_pulse")
    rad, farm = "ffpa_env_nuclear_meltdown_v1", "ffpa_env_irrigation_decay_v1"
    assert site[rad] == Decimal("4.3") and site[farm] == Decimal(".5")
    first["controller"] = second["owner"]
    second["owner"]["in_default"] = True
    game.fire("on_monthly_pulse")
    assert site[rad] == Decimal("4.3") and site[farm] == Decimal(".5")
    # Resume a copy of the scope graph across a pulse. This checks the script model only.
    game = deepcopy(game)
    site, = game.regions
    first, second = site["states"]
    first["controller"] = first["owner"]
    site["states"].pop()
    first[HAZMAT] = station("hazmat", 5, 3)
    game.fire("on_state_owner_change", first)
    assert first[HAZMAT]["level"] == 3 and first[HAZMAT]["pm"].endswith("_3")
    assert site[rad] == Decimal("4.3") and site[farm] == Decimal(".5")
    for n in (4, 5, 6):
        first[HAZMAT] = station("hazmat", n, 2)
        game.fire("on_monthly_pulse")
        assert first[HAZMAT]["level"] == 3 and first[HAZMAT]["pm"].endswith("_2")
    for track in TRACKS.values():
        for amount in ("-12", "12", "240"):
            game.run(site, [f"ffpa_env_prepare_{track}", "=", ["MONTHS", "=", amount]])
        assert len(site["traits"]) == 2
    assert 107 < site[rad] < 108 and 59 < site[farm] < 60
    first[HAZMAT] = station("hazmat")
    game.fire("on_monthly_pulse")
    assert site["traits"] == {PREFIX+"nuclear_fallout", PREFIX+"farmland_degradation"}
    assert site["ffpa_env_nuclear_fallout_v1"] == site["ffpa_env_farmland_degradation_v1"] == 0
    site["states"].append(second)
    second["owner"]["in_default"] = False
    site["ffpa_env_nuclear_fallout_v1"] = 65
    game.fire("on_monthly_pulse")
    assert all(HAZMAT not in st and HYDRO in st for st in site["states"])
    first[HAZMAT] = station("hazmat")  # late completion after clearance
    game.fire("on_monthly_pulse")
    assert HAZMAT not in first and not game.test(first, "ffpa_env_unstarted_hazmat", "=", "yes")


def policies():
    def decision(tier, **kw):
        game, site, state = example(tier, is_ai=True, **kw)
        owner = state["owner"]
        for _ in range(2):
            game.fire("on_monthly_pulse")
        assert not owner["orders"]
        game.fire("on_monthly_pulse")
        assert len(owner["orders"]) <= 1
        return bool(owner["orders"])

    for tier in TARGET:
        assert decision(tier)
        # A blocked native first order must also be skipped on the AI path.
        game, _, state = example(tier, is_ai=True)
        state["can_construct_building"].clear()
        for _ in range(3):
            game.fire("on_monthly_pulse")
        assert not state["owner"]["orders"], tier
        assert decision(tier, construction_queue_num_queued_government_levels=1,
                        construction_queue_government_duration=25)
        for block in [dict(in_default=True), dict(is_at_war=True), dict(is_construction_paused=True),
                      dict(has_modifier={"declared_bankruptcy"}), dict(net_total_income=-1),
                      dict(construction_queue_num_queued_government_levels=1, construction_queue_government_duration=26),
                      {"modifier:country_construction_add": 0}, dict(ffpa_critical_shortage=True),
                      dict(fixed_expenses=25000), dict(is_country_type="decentralized")]:
            assert not decision(tier, **block), (tier, block)
    poor = dict(fixed_income=7500, fixed_expenses=7400, net_total_income=50, gold_reserves=15600)
    assert decision("nuclear_meltdown", **poor) and not decision("nuclear_fallout", **poor)
    assert not decision("nuclear_ruins", **dict(poor, gold_reserves=15599))
    assert not decision("hydro_collapse", gold_reserves=6499)
    game, site, state = example("farmland_degradation", is_ai=True)
    owner = state["owner"]
    candidates = [state]
    for tier in ("irrigation_decay", "hydro_collapse", "petrochem_toxic", "petrochem_toxic_severe",
                 "nuclear_fallout", "nuclear_ruins", "nuclear_meltdown"):
        place = region()
        place["traits"].add(PREFIX+tier)
        candidates.append(holding(place, owner))
    ranks = [game.value(s, "ffpa_env_ai_rank") for s in candidates]
    assert ranks == [Decimal(x)+Decimal(".25") for x in (15,25,40,50,70,80,110,120)]
    game.run(owner, ["ffpa_env_ai_assign", "=", "yes"])
    best, building = owner["orders"][0]
    assert best is candidates[-1] and building == HAZMAT[2:]
    best[HAZMAT] = station("hazmat", 0, queued=1)
    assert not game.test(owner, "ffpa_env_ai_ready", "=", "yes")
    best[HAZMAT] = station("hazmat", 1)
    assert game.test(best, "ffpa_env_ai_hazmat", "=", "yes")
    for level, staff, shortage in ((3,1,False), (1,.84,False), (1,1,True)):
        best[HAZMAT] = station("hazmat", level, staff=staff, shortage=shortage)
        assert not game.test(best, "ffpa_env_ai_hazmat", "=", "yes")
    owner["states"] = [state, best]
    assert not game.test(state, "ffpa_env_ai_hydro", "=", "yes")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    catalog, rows = load(SOURCE)
    roots = economy_roots(arguments(check_loaded=True))
    keys = registry(roots, catalog, rows)
    atlas(roots, rows)
    routes(catalog)
    transfers()
    policies()
    print(f"PASS: {len(roots)-1} mods, {keys} bilingual keys, 373 placements, 117 governments, "
          "104 split regions, 108 split sites, 8 routes, 960 unattended months, split/merge, queued cleanup, quarterly AI")
