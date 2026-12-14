#!/usr/bin/env python3
"""Check shipped, layered history independently of the generator's selections."""
from collections import Counter, defaultdict
from pathlib import Path
import re
import json

import opening_spec as spec
from generate_opening_rebalance import COUNTRY_DEFS, OBJECTIVES, arguments, connected
from opening_economy import (ALASKA, COMPENSATION, COUNTRY_HISTORY, FISH, LOG, TRADE, TRADE_PM,
                             ResourceLimits, economy_roots, level, population_target)
from opening_world import (RESOURCES, SPARSE_FILE, Geography, History, history_path,
                           layered_files, read, read_defs)
from pdx_script import ROOT, entries, mapping, parse


def check_localization(tags):
    collections = []
    for lang in ("english", "simp_chinese"):
        found = set()
        for path in sorted((ROOT / "localization" / lang).glob("*.yml")):
            assert path.read_bytes().startswith(b"\xef\xbb\xbf"), path
            lines = read(path).splitlines()
            assert lines[0] == "l_" + lang + ":"
            for line in lines[1:]:
                if not line.strip() or line.lstrip().startswith("#"):
                    continue
                match = re.match(r'^\s*([^\s:]+):\d*\s+".+"\s*$', line)
                assert match and match[1] not in found, (path, line)
                found.add(match[1])
        collections.append(found)
    assert collections[0] == collections[1]
    assert tags | {t + "_ADJ" for t in tags} <= collections[0]
    return len(collections[0])


def check_objectives(compat, active, visible):
    expected = parse(compat / OBJECTIVES)
    for key, _, body in entries(expected):
        fields = mapping(body)
        assert fields.get("illustration"), (key, "missing 1.15 illustration")
        tags = fields["recommended_tags"]
        tags[:] = [tag for tag in tags if tag in active]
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
    print(f"PASS {len(seen)} Firefall objectives with compatibility illustrations; "
          f"all {total} recommended starts own land and are recognized")


def check_playset(args, new, active):
    mods = [Path(m["path"]).resolve() for m in json.loads(read(args.load_order))["enabledMods"]]
    roots = [args.game_root] + mods
    firefall, compat = args.firefall_root.resolve(), args.compat_root.resolve()
    assert all(r.is_dir() for r in roots) and roots.index(firefall) < roots.index(compat) < roots.index(ROOT)
    after_firefall = roots[roots.index(firefall):]
    resets = [json.loads(read(r / ".metadata/metadata.json")).get("game_custom_data", {}).get("replace_paths", [])
              for r in after_firefall]
    required = [COUNTRY_DEFS, COUNTRY_HISTORY, Path(SPARSE_FILE), OBJECTIVES,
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
        elif directory != "common/history/countries":
            for p in visible:
                if ROOT in p.parents:
                    continue
                assert not re.search(r"(?m)^\s*(create_(state|pop|building)|region_state:)", read(p)), p
    print(f"PASS effective opening history and new tag uniqueness across {len(roots)-1} enabled mods")


def check_economy(world, base, defs, active, geo, limits):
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
                placed[state, tag][name] = level(row, state, tag)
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
    print(f"PASS {len(capitals)} capital trade centers; {sites} recognized holdings; "
          f"resource levels 0/1/2/3: {[totals[n] for n in range(4)]}")
    for b in RESOURCES:
        print(f"  {b}: holdings at 0/1/2/3: {[by_type[b][n] for n in range(4)]}; "
              f"levels: {sum(n * count for n, count in by_type[b].items())}")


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
    assert len(active) == 227
    assert len(spec.TIER2) == 21 and spec.TIER2 | spec.SURVIVORS <= active
    assert len(spec.SURVIVORS) == 12 and spec.SPARSE <= tags - active
    assert new == {spec.new_tag(state, hub) for state, hub, _, _ in spec.NEW} <= active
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
                assert (s, t) not in ports and (t not in new or n == 1), (s, t, n)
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
    histories = {k.removeprefix("c:"): body for k, op, body in entries(mapping(parse(ROOT / COUNTRY_HISTORY))["COUNTRIES"]) if op == "?="}
    assert set(histories) == new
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
    check_economy(world, base, defs, active, geo, ResourceLimits(roots, args.firefall_root.resolve(), active))
    if args.load_order:
        check_playset(args, new, active)
    else:
        check_objectives(args.compat_root, active, [ROOT / OBJECTIVES])
    keys = check_localization(new)
    for path in (ROOT / "common").rglob("*.txt"):
        parse(path)
    json.loads(read(ROOT / ".metadata/metadata.json"))
    print(f"PASS {len(active)} recognized, {len(new)} new; {len(quotas)} regional quotas; "
          "21/21 Tier-2, 12/12 survivors, 4/4 wilderness tags; Illinois sole split")
    print(f"PASS {len(owners)} unique provinces, xC02050=N53; {len(ports)} ports cover "
          f"{len(coastal_countries)} coastal countries; no port without a coastal holding or its regional hub; "
          f"0 unmatched decentralized homelands, {len(active - islands)} mainland/frontier countries checked")
    print(f"PASS {len(spec.REMOVE)} named culture cleanup entries; population floors/caps, 3 regional pools, "
          f"6 survivor garrisons; {keys} bilingual BOM keys; script structure and metadata")


if __name__ == "__main__":
    main()
