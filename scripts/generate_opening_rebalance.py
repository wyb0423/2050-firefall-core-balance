#!/usr/bin/env python3
"""Build reproducible Firefall opening history from the installed 1.15 inputs."""
import argparse
from collections import Counter, defaultdict, deque
from bisect import bisect_left
from copy import deepcopy
from pathlib import Path
import re
from zlib import crc32

import opening_spec as spec
from opening_politics import political_files
from opening_economy import (ALASKA, COMPENSATION, COUNTRY_HISTORY, LOG, SUPPLY, SUPPLY_PM,
                             TRADE, TRADE_PM, ResourceLimits, economy_roots, level,
                             population_target, production_plan)
from opening_world import (RESOURCES, SPARSE_FILE, Geography, History, distribute,
                           format_fields, history_path, read, read_defs, render_history)
from pdx_script import ROOT, entries, mapping, parse

COUNTRY_DEFS = Path("common/country_definitions/zzzz_ffpa_opening_countries.txt")
OBJECTIVES = Path("common/objectives/tff_objectives.txt")
FORMATIONS = Path("common/history/military_formations/zzzz_ffpa_enclave_fleets.txt")
ENCLAVE_MIGRATION = Path("common/history/countries/zzzzz_ffpa_enclave_migration.txt")


def bind_opening_art(source):
    """Replace only the two texture slots on each 1.15 recommended start."""
    cards = {
        'survivors': ('hegemony', 'hegemon'),
        'state_regimes': ('egalitarian_society', 'great_game'),
        'city_states': ('economic_dominance', 'economic_dominance'),
    }
    for key, (strip, portrait) in cards.items():
        for field, directory, previous, suffix in [
            ('illustration', 'illustrations/journal', f'game_obj_illu_{strip}', 'strip'),
            ('enabled_background', 'icons/objectives', f'{portrait}_illu', 'portrait'),
        ]:
            slot = f'{field} = "gfx/interface/{directory}/'
            old = (slot + previous + '.dds"').encode()
            if source.count(old) != 1:
                raise ValueError(f'Check compatibility art for {key}: {field}')
            source = source.replace(old, (slot + f'ffcb_{key}_{suffix}.dds"').encode())
    return source


def recommended_tag_spans(source):
    """Yield each recommended tag and its removable byte range in the compat file."""
    # Include indentation and newline for a standalone tag. For inline tags or
    # tags with trailing comments, remove only the token.
    pattern = rb'(?m)#[^\r\n]*|"(?:\\.|[^"\\])*"|^[ \t]*[\w-]+[ \t]*\r?\n|[{}=]|[^\s{}=#"]+'
    tokens = (m for m in re.finditer(pattern, source) if not m[0].startswith(b"#"))
    for field in tokens:
        if field[0].strip() != b"recommended_tags":
            continue
        operator, opening = next(tokens)[0], next(tokens)[0]
        assert (operator, opening) == (b"=", b"{"), "expected recommended_tags list"
        for token in tokens:
            tag = token[0].strip()
            if tag == b"}":
                break
            assert re.fullmatch(rb"[\w-]+", tag), ("invalid recommended tag", tag)
            yield tag.decode("ascii"), token.span()
        else:
            raise ValueError("unclosed recommended_tags list")


def arguments(check_loaded=False):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("game", "firefall", "compat"):
        parser.add_argument("--" + name + "-root", type=Path, required=True)
    parser.add_argument("--techres-root", type=Path, help="Tech & Res, otherwise located by mod ID")
    if check_loaded:
        parser.add_argument("--load-order", type=Path, help="Launcher content_load.json")
    else:
        parser.add_argument("--check", action="store_true")
    return parser.parse_args()


def choose_retained(world, defs, geo, recommended):
    existing = {t for t, d in defs.items() if d["country_type"] == "recognized"}
    assert len(existing) == 282
    # These two local anchors are the only sources for their region's homelands.
    keep = (spec.TIER2 | spec.SURVIVORS | spec.ADD.keys() | {"ZZZGUATEMALAPORT", "ZZZFLANDERSPORT"}) - {"WWA"}
    homes = {t: defs[t]["capital"] for t in existing}
    start = {t: min(world.lands[homes[t]][t]) for t in existing}
    regional = defaultdict(set)
    for t, state in homes.items():
        regional[geo.region[state]].add(t)
    incoming = Counter(geo.region["STATE_" + state] for state, *_ in spec.NEW)
    incoming[geo.region[spec.PERTH]] += 1
    selected = set()
    for region, tags in sorted(regional.items()):
        quota = spec.SELECTION_QUOTAS[region] - incoming[region]
        chosen = tags & keep
        # A full-state singleton has no decentralized local recipient.
        chosen |= {t for t in tags if len(world.lands[homes[t]]) == 1}
        for state in sorted({homes[t] for t in tags}):
            local = set(world.lands[state])
            if local <= tags and not local & chosen:
                chosen.add(max(local, key=lambda t: (t not in spec.AVOID, t in recommended,
                                                      sum(world.pops[state, t].values()), t)))
        assert len(chosen) <= quota, (region, chosen, quota)
        while len(chosen) < quota:
            occupied = {homes[t] for t in chosen}
            candidates = {t for t in tags - chosen if homes[t] not in occupied}
            def score(t):
                pop = sum(world.pops[homes[t], t].values())
                distance = min((geo.distance(start[t], start[k]) for k in chosen), default=0)
                return (t not in spec.AVOID, t in recommended, defs[t]["tier"] != "city_state",
                        pop >= 100000, distance, pop, t)
            chosen.add(max(candidates, key=score))
        selected.update(chosen)
    assert keep <= selected
    return selected, existing - selected


def retire(world, defs, removed):
    for state, tags in world.lands.items():
        for old in sorted(tags.keys() & removed):
            local = [t for t in tags if t not in removed and defs[t]["country_type"] == "decentralized"]
            if not local:
                local = [t for t in tags if t not in removed]
            assert local, (state, old)
            receiver = max(local, key=lambda t: (len(tags[t]), t))
            tags[receiver].update(tags.pop(old))
            world.pops[state, receiver].update(world.pops.pop((state, old)))
            world.buildings.pop((state, old), None)


def setup_sparse(world):
    # Keep the existing later history as the sole owner of its wilderness and
    # Alaska/Yukon compensation. Do not issue two create_state orders per province.
    sparse = History()
    sparse.load(ROOT / SPARSE_FILE, "states")
    for state, tags in sparse.lands.items():
        old, = world.lands[state]
        for land in tags.values():
            assert land <= world.lands[state][old]
            world.lands[state][old] -= land
        if not world.lands[state][old]:
            assert (state, old) == ("STATE_YUKON_TERRITORY", "WAK")
            del world.lands[state][old]
            del world.pops[state, old]
            del world.buildings[state, old]
    # Superseded upstream building levels are supplied once in the existing overlay.
    alaska = world.buildings["STATE_ALASKA", "WAK"]
    overwritten = {'"building_government_administration"', '"building_paper_mill"', '"building_logging_camp"'}
    alaska[:] = [b for b in alaska if mapping(b)["building"] not in overwritten]
    return sparse.lands


def connected(start, allowed, edges):
    visited, queue = {start}, deque([start])
    while queue:
        p = queue.popleft()
        for n in sorted(edges[p] & allowed - visited):
            visited.add(n)
            queue.append(n)
    return visited


def city_cluster(hub, donor, geo):
    component = connected(hub, donor, geo.edges)
    # Grow outward in distance order. If a candidate cuts the remaining land,
    # try another compact five-province shape around the same hub.
    visited = set()
    def grow(cluster):
        key = frozenset(cluster)
        if key in visited:
            return None
        visited.add(key)
        if len(cluster) == 5:
            rest = component - cluster
            if not rest or connected(min(rest), rest, geo.edges) == rest:
                return cluster
            return None
        border = set.union(*(geo.edges[p] for p in cluster)) & component - cluster
        for p in sorted(border, key=lambda n: (geo.distance(hub, n), n)):
            result = grow(cluster | {p})
            if result:
                return result
        return None
    result = grow({hub})
    assert result, f"No five-province city cluster preserving donor connectivity around {hub}"
    return result


def culture_religions(firefall):
    result = {}
    for path in sorted((firefall / "common/cultures").glob("*.txt")):
        for culture, _, body in entries(parse(path)):
            if "religion" in body:
                result[culture] = body[body.index("religion") + 2]
    return result


def building(tag, name, levels, pm=None):
    fields = ["building", "=", '"building_' + name + '"', "add_ownership", "=",
              ["country", "=", ["country", "=", '"c:' + tag + '"', "levels", "=", str(levels)]],
              "reserves", "=", "1"]
    if pm:
        fields.extend(["activate_production_methods", "=", ['"pm_' + pm + '"']])
    return fields


def settle_australia(world, defs, geo, religions):
    state = spec.PERTH
    assert "WWA" not in defs and set(world.lands[state]) == {"K48"}
    defs["WWA"] = dict(color=["46", "112", "138"], country_type="recognized",
                       tier="principality", cultures=["australian"], religion="protestant",
                       capital=state)
    donor = world.lands[state]["K48"]
    city, port = geo.hubs[state]["city"], geo.hubs[state]["port"]
    # The distant port hub is 19 land edges from Perth. Keep a compact city
    # on the same sea instead of cutting K48 in two with an inland corridor.
    assert city in donor and geo.edges[city] & geo.edges[port] & geo.seas
    queue, cluster = deque([city]), {city}
    while len(cluster) < 12:
        neighbors = geo.edges[queue.popleft()] & donor - cluster - geo.impassable[state]
        for p in sorted(neighbors, key=lambda p: (geo.distance(city, p), p)):
            cluster.add(p)
            queue.append(p)
            if len(cluster) == 12:
                break
    assert port not in cluster and connected(port, donor - cluster, geo.edges) == donor - cluster
    population = world.pops[state, "K48"]
    local = distribute(population, sum(population.values()) * len(cluster) // len(donor))
    population.subtract(local)
    donor.difference_update(cluster)
    world.lands[state]["WWA"] = cluster
    # Firefall has no separate Aboriginal culture. Keep the local population,
    # then add resettled workers and dependants from surviving cultures.
    people = world.pops[state, "WWA"]
    people.update(local)
    for culture, job, size in (
        ("australian", "soldiers", 128_400), ("australian", "officers", 8_200),
        ("australian", "farmers", 63_700), ("australian", "machinists", 41_600),
        ("australian", "academics", 9_800), ("british", "engineers", 12_300),
        ("british", None, 96_500), ("maori", None, 34_200),
    ):
        assert culture in religions
        attrs = (("culture", culture),) + ((("pop_type", job),) if job else ())
        people[attrs] += size
    people[(("culture", "australian"),)] += spec.PERTH_POPULATION - sum(people.values())
    world.buildings[state, "WWA"] = [
        building("WWA", "barrack", 20, "no_organization"),
        building("WWA", "government_administration", 8, "vertical_filing_cabinets"),
        building("WWA", "port", 2, "basic_port"),
        building("WWA", "paper_mill", 5), building("WWA", "power_plant", 2),
        building("WWA", "tooling_workshop", 2), building("WWA", "motor_industry", 1),
        building("WWA", "steel_mill", 2), building("WWA", "wheat_farm", 3),
        building("WWA", "university", 2),
    ]
    for state, size in spec.FOOTHOLDS.items():
        donor = world.lands[state]["K48"]
        port = geo.hubs[state]["port"]
        assert port in donor
        mainland = connected(port, donor, geo.edges)
        # South Australia's offshore pair is a separate pre-existing component.
        candidates = geo.edges[port] & mainland - geo.impassable[state]
        for p in sorted(candidates, key=lambda p: (geo.distance(port, p), p)):
            rest = mainland - {port, p}
            if geo.edges[p] & geo.edges[port] & geo.seas and connected(min(rest), rest, geo.edges) == rest:
                world.lands[state]["WTS"] = {port, p}
                donor.difference_update({port, p})
                break
        else:
            raise ValueError(f"No connected coastal foothold at {state}")
        pool = world.pops[state, "K48"]
        assert sum(pool.values()) > size
        world.pops[state, "WTS"] = distribute(pool, size)
        pool.subtract(world.pops[state, "WTS"])
        world.buildings[state, "WTS"] = [building("WTS", "port", 1, "basic_port")]


def reinforce_survivors(world):
    overlay = History()
    overlay.load(ROOT / "common/history/pops" / COMPENSATION, "pops")
    for tag, target in spec.REINFORCEMENTS.items():
        # Scale all holdings and occupations together. The later Alaska file
        # still contributes its full share, so write only the difference here.
        counts = {(state, attrs): size for (state, t), pops in world.pops.items()
                  if t == tag for attrs, size in (pops + overlay.pops[state, t]).items()}
        for (state, attrs), size in distribute(counts, target).items():
            world.pops[state, tag][attrs] = size - overlay.pops[state, tag][attrs]
            assert world.pops[state, tag][attrs] > 0


def equip_enclaves(world, defs, geo):
    """Add one fleet and one decaying grant per coastal survivor at game start."""
    countries, formations = [], []
    for tag, region in spec.FLEET_REGIONS.items():
        capital = defs[tag]["capital"]
        assert geo.region[capital] == region and geo.has_sea_coast(capital, world.lands[capital][tag]), tag
        rows = world.buildings[capital, tag]
        port, = [row for row in rows if mapping(row)["building"] == '"building_port"']
        assert level(port, capital, tag) in (1, 2)
        rows[rows.index(port)] = building(tag, "port", 2, "basic_port")
        rows.append(building(tag, "naval_administration", 14 if tag in spec.MAJOR else 8,
                             "simple_sailor_recruitment"))
        # 1.15.3 supplies naval construction through the unified shipyard.
        rows.append(building(tag, "shipyard", 2 if tag in spec.CORE else 1, "metal_shipbuilding"))

        profile, grants = [], []
        if tag == "WWA":
            profile = ["tff_laws_survivor_02", "=", "yes", "tff_tech_advanced", "=", "yes"]
            grants.extend(["tff_startup_colonization", "tff_startup_income_survivor",
                           "tff_startup_construction_survivor"])
        grants.append("ffpa_enclave_fleet_subsidy_" + ("major" if tag in spec.MAJOR else "mid"))
        for name in grants:
            profile.extend(["add_modifier", "=", dict(name=name, years="100", is_decaying="yes")])
        countries.append(("c:" + tag, "?=", profile))

        fleet = ["type", "=", "fleet", "hq_region", "=", "sr:region_" + region,
                 "name", "=", "ffpa_enclave_fleet_" + tag]
        for ship, count in spec.fleet_composition(tag).items():
            fleet.extend(["ship", "=", dict(type="ship_type:ship_type_" + ship, count=str(count))])
        formations.append(("c:" + tag, "?=", ["create_military_formation", "=", fleet]))
    return ("\n".join(format_fields(countries, 1)) + "\n",
            "\n".join(["MILITARY_FORMATIONS = {", *format_fields(formations, 1), "}", ""]))


def found_cities(world, defs, geo, religions):
    templates = []
    for i, (name, hub_type, en, zh) in enumerate(spec.NEW):
        state, tag = "STATE_" + name, spec.new_tag(name, hub_type)
        assert tag not in defs
        hub = geo.hubs[state][hub_type]
        donor, = world.lands[state]
        assert defs[donor]["country_type"] == "decentralized"
        land = world.lands[state][donor]
        cluster = city_cluster(hub, land, geo)
        assert hub in land and len(cluster) == 5 and land - cluster, (state, len(cluster))
        world.lands[state][tag] = cluster
        land.difference_update(cluster)
        pool = world.pops[state, donor]
        total = sum(pool.values())
        allocated = distribute(pool, max(400000, min(1500000, total // 3)))
        assert sum(allocated.values()) < total
        world.pops[state, tag] = allocated
        pool.subtract(allocated)
        cultures, faiths = Counter(), Counter()
        for attrs, size in allocated.items():
            record = dict(attrs)
            culture = record["culture"]
            cultures[culture] += size
            faiths[record.get("religion", religions[culture])] += size
        native = [c for c, n in cultures.most_common() if c in world.homelands[state]]
        assert native, state
        # Use the local majority homeland. Preserve the Pashtun, Marathi and
        # Sinhala settlement anchors even where another group has a local plurality.
        primary = [native[0]]
        anchor = {"KABUL": "pashtun", "BOMBAY": "marathi", "CEYLON": "sinhala"}.get(name)
        if anchor and anchor not in primary:
            assert anchor in native
            primary.append(anchor)
        # Distinct deterministic colours, kept away from both ends of the RGB range.
        color = [str(48 + (i * shift + base) % 160) for shift, base in ((61, 5), (83, 51), (37, 111))]
        defs[tag] = dict(color=color, country_type="recognized", tier="city_state",
                         cultures=primary, religion=faiths.most_common(1)[0][0], capital=state)
        pop = sum(allocated.values())
        # Firefall city-state medians by population band (0.4–1.5M).
        band = bisect_left((500000, 800000, 1100000), pop)
        government, barracks = ((1, 2), (1, 3), (2, 4), (3, 6))[band]
        world.buildings[state, tag] = [
            building(tag, "government_administration", government, "vertical_filing_cabinets"),
            building(tag, "paper_mill", 5),
            building(tag, "barrack", barracks, "no_organization"),
        ]
        templates.append((tag, en, zh))
    return templates


def port_path(land, donor, port, geo):
    """Shortest same-state coastal corridor with at most two intermediate tiles."""
    if not any(geo.edges[p] & geo.seas for p in land):
        return []
    queue, seen = deque([(port, [port])]), {port}
    while queue:
        p, route = queue.popleft()
        if geo.edges[p] & land:
            return route
        if len(route) < 3:
            for n in sorted(geo.edges[p] & donor - seen):
                if geo.edges[n] & geo.seas:
                    queue.append((n, route + [n]))
                    seen.add(n)
    return []


def fix_ports(world, defs, geo):
    for (state, tag), buildings in sorted(world.buildings.items()):
        ports = [b for b in buildings if mapping(b)["building"] == '"building_port"']
        land, port = world.lands[state][tag], geo.hubs[state].get("port")
        if not ports or port in land:
            continue
        for owner, donor in world.lands[state].items():
            if port not in donor or defs[owner]["country_type"] != "decentralized":
                continue
            route = port_path(land, donor, port, geo)
            if route:
                original = connected(port, donor, geo.edges)
                remaining = original - set(route)
                if remaining and connected(min(remaining), remaining, geo.edges) == remaining:
                    donor.difference_update(route)
                    land.update(route)
        if port not in land and not geo.has_sea_coast(state, land):
            buildings[:] = [b for b in buildings if b not in ports]


def smooth(world, defs, geo, retained):
    anchor_regions = set("western_europe central_europe southern_europe eastern_europe balkans atlantic_coast great_plains pacific_coast".split())
    for (state, tag), counts in world.pops.items():
        pop = sum(counts.values())
        if defs[tag]["country_type"] == "decentralized":
            if geo.region[state] in spec.POOL_REGIONS:
                world.pops[state, tag] = distribute(counts, round(pop * .8))
            continue
        if tag not in retained:
            continue
        total = pop
        if tag in {"ZZZBUENOSAIRES", "ZZZSOUTHERNMANCHURIA"}:
            total = 5000000
        elif tag not in spec.SURVIVORS and pop > 3000000 and len(world.lands[state][tag]) <= 5:
            total = 2750000
        elif tag == "ZZZSOUTHCAROLINAMINE":
            total = 950000
        elif geo.region[state] in anchor_regions and tag not in spec.SURVIVORS:
            total = max(500000, pop)
        else:
            total = max(175000, pop)
        if total != pop:
            world.pops[state, tag] = distribute(counts, total)
    for (state, tag), buildings in world.buildings.items():
        if tag in spec.BARRACKS:
            for b in buildings:
                if mapping(b)["building"] == '"building_barrack"':
                    levels = mapping(mapping(b)["add_ownership"])["country"]
                    if mapping(levels)["levels"] == "50":
                        levels[levels.index("levels") + 2] = "24"


def resettle(world, defs, active):
    """Transfer real holdings and complete population records after the legacy population pass."""
    before = sum(world.pops.values(), Counter())
    paris, rhone, ural = "STATE_ILE_DE_FRANCE", "STATE_RHONE", "STATE_URAL"
    assert set(world.lands[paris]) == {spec.PARIS}
    assert set(world.lands[rhone]) == {"N83", "N84"}
    assert set(world.lands[ural]) == {"L74"}
    assert all("N83" not in land for s, land in world.lands.items() if s != rhone)
    assert world.lands["STATE_UFA"]["L74"]
    # N83 has surrendered its entire Rhône holding. L74 still governs Ufa and Surgut.
    defs["N83"]["capital"] = paris
    defs["L74"]["capital"] = "STATE_UFA"
    defs[spec.ISLAND]["tier"] = "city_state"
    for tag, extra in spec.PRIMARY.items():
        if extra not in defs[tag]["cultures"]:
            defs[tag]["cultures"].append(extra)
    for tag, (state, target) in spec.REGIMES.items():
        assert tag not in defs
        french = state == rhone
        defs[tag] = dict(color=["69", "109", "163"] if french else ["129", "84", "65"],
                         country_type="recognized", tier="principality", capital=state,
                         cultures=["french" if french else "russian"],
                         religion="catholic" if french else "orthodox")
        lands = world.lands[state]
        for old in lands:
            world.pops[state, tag].update(world.pops.pop((state, old)))
            old_buildings = world.buildings.pop((state, old), [])
            assert not old_buildings, (state, old)
        world.lands[state] = {tag: set.union(*lands.values())}
        if french:
            donors = {(paris, spec.PARIS)}
        else:
            donors = {(s, t) for s, t in world.pops if s in spec.EVACUATION
                      and defs[t]["country_type"] == "decentralized"}
        sizes = {plot: sum(world.pops[plot].values()) for plot in donors}
        for plot, n in distribute(sizes, target - sum(world.pops[state, tag].values())).items():
            assert 0 < n < sizes[plot]
            people = distribute(world.pops[plot], n)
            world.pops[plot] -= people
            world.pops[state, tag].update(people)
        assert sum(world.pops[state, tag].values()) == target
        world.buildings[state, tag] = [
            building(tag, "government_administration", 8 if french else 4, "vertical_filing_cabinets"),
            building(tag, "paper_mill", 5),
            building(tag, "barrack", 20 if french else 8, "no_organization"),
        ]
    world.lands[paris] = {"N83": world.lands[paris][spec.PARIS]}
    world.pops[paris, "N83"] = world.pops.pop((paris, spec.PARIS))
    world.buildings.pop((paris, spec.PARIS))
    active.remove(spec.PARIS)
    active.update(spec.REGIMES)
    assert before == sum(world.pops.values(), Counter())


def seed_economy(world, defs, geo, sparse, limits):
    overlay = History()
    for kind in ("pops", "buildings"):
        overlay.load(ROOT / "common/history" / kind / COMPENSATION, kind)
    locked = Counter()
    for (state, tag), rows in overlay.buildings.items():
        for row in rows:
            name = mapping(row)["building"].strip('"')
            if name in RESOURCES:
                assert (state, tag) == ALASKA and name == LOG
                locked[name] += level(row, state, tag)
    assert locked == {LOG: 2}
    distribution = Counter()
    for state, owners in world.lands.items():
        for tag, caps in limits.capacities(geo, state, owners | sparse.get(state, {})):
            plot = state, tag
            rows = world.buildings[plot]
            existing = {}
            keep = []
            for row in rows:
                name = mapping(row)["building"].strip('"')
                assert name != SUPPLY, (plot, "upstream already seeds capital supply")
                if name in RESOURCES:
                    assert name not in existing, (plot, name)
                    existing[name] = row
                elif name != TRADE:
                    keep.append(row)
            if state == defs[tag]["capital"]:
                owner = ["type", "=", f'"{TRADE}"', "country", "=", f'"c:{tag}"',
                         "levels", "=", "1", "region", "=", f'"{state}"']
                keep.append(["building", "=", f'"{TRADE}"', "add_ownership", "=", ["building", "=", owner],
                             "reserves", "=", "1", "activate_production_methods", "=", [TRADE_PM]])
                # Seed only the capital facility. Firefall still owns yearly repairs and cleanup.
                keep.append(["building", "=", f'"{SUPPLY}"', "level", "=", "1",
                             "activate_production_methods", "=", [f'"{SUPPLY_PM}"']])
            fixed = locked if plot == ALASKA else Counter()
            # Preserve legal upstream levels. The Alaska overlay owns its entire logging entry.
            levels = Counter({b: min(level(row, state, tag), caps[b])
                              for b, row in existing.items() if b not in fixed})
            pop = sum(world.pops[plot].values()) + sum(overlay.pops[plot].values())
            target = max(population_target(pop), sum(fixed.values()) + sum(levels.values()))
            assert target <= 3, (plot, fixed, levels)
            # Rotate equal candidates by holding, then favor the least represented resource.
            start = crc32(f"{state}/{tag}".encode()) % len(RESOURCES)
            priority = RESOURCES[start:] + RESOURCES[:start]
            while sum(levels.values()) + sum(fixed.values()) < target:
                available = [b for b in priority if b not in fixed and levels[b] < caps[b]]
                if not available:
                    break
                levels[min(available, key=levels.__getitem__)] += 1
            for name in RESOURCES:
                n = levels[name]
                if n:
                    row = existing.get(name)
                    if row is None or level(row, state, tag) != n:
                        row = building(tag, name.removeprefix("building_"), n)
                    keep.append(row)
            world.buildings[plot] = keep
            distribution[sum(levels.values()) + sum(fixed.values())] += 1
    print("Base resource levels (holdings):", {n: distribution[n] for n in range(4)})


def add_production(world, limits):
    for plot, changes in production_plan().items():
        state, tag = plot
        assert tag in limits.technologies and tag in world.lands[state], plot
        rows = world.buildings[plot]
        for name, item in changes.items():
            assert limits.allowed(tag, name), (plot, name)
            existing = [b for b in rows if mapping(b)["building"] == f'"{name}"']
            assert len(existing) == int(item.before > 0), (plot, name, item)
            if existing:
                # A second create_building of the same type can overwrite the first.
                row, = existing
                assert level(row, state, tag) == item.before and "activate_production_methods" not in row, (plot, name)
                owner = mapping(mapping(row)["add_ownership"])["country"]
                owner[owner.index("levels") + 2] = str(item.before + item.add)
            else:
                row = building(tag, name.removeprefix("building_"), item.add)
                rows.append(row)
            row.extend(["activate_production_methods", "=", [f'"{pm}"' for pm in item.methods]])


def compile_opening(args):
    ff = args.firefall_root
    world, defs = History(ff), read_defs(ff)
    original = deepcopy(defs)
    roots = economy_roots(args)
    geo = Geography(args.game_root, ff, args.compat_root, roots)
    objectives = (args.compat_root / OBJECTIVES).read_bytes()
    tag_spans = list(recommended_tag_spans(objectives))
    recommended = {tag for tag, _ in tag_spans}
    retained, removed = choose_retained(world, defs, geo, recommended)
    retire(world, defs, removed)
    clash = "xC02050"
    # Geography sees the final map. History(ff) still reads the raw double assignment.
    owners = {state for state, land in geo.provinces.items() if clash in land}
    assert owners in ({"STATE_SOUTH_CAMEROON"}, {"STATE_SOUTH_CAMEROON", "STATE_NORTH_ANGOLA"}), owners
    assert clash in world.lands["STATE_SOUTH_CAMEROON"]["N53"]
    assert not geo.edges[clash] & (geo.provinces["STATE_NORTH_ANGOLA"] | geo.provinces["STATE_SOUTH_CAMEROON"])
    duplicate = world.lands["STATE_NORTH_ANGOLA"].pop("M63")
    assert duplicate == {clash}, duplicate
    world.pops["STATE_NORTH_ANGOLA", "M62"].update(world.pops.pop(("STATE_NORTH_ANGOLA", "M63")))
    sparse = setup_sparse(world)
    world.homelands["STATE_PALESTINE"].append("arab")
    for tag, drops in spec.REMOVE.items():
        defs[tag]["cultures"] = [c for c in defs[tag]["cultures"] if c not in drops]
    for tag, adds in spec.ADD.items():
        assert tag in retained
        defs[tag]["cultures"] = list(dict.fromkeys(defs[tag]["cultures"] + adds))
    religions = culture_religions(ff)
    cities = found_cities(world, defs, geo, religions)
    smooth(world, defs, geo, retained)
    fix_ports(world, defs, geo)
    settle_australia(world, defs, geo, religions)
    reinforce_survivors(world)
    active = retained | {tag for tag, _, _ in cities} | {"WWA"}
    resettle(world, defs, active)
    # New ports must not trigger the existing historical land transfers.
    for tag, _, _ in cities:
        state = defs[tag]["capital"]
        land = world.lands[state][tag]
        if geo.hubs[state].get("port") in land or geo.has_sea_coast(state, land):
            world.buildings[state, tag].append(building(tag, "port", 1, "basic_port"))
    template = read(ff / "common/history/countries/zzznewhampshirewood.txt")
    template = template[template.index("\tc:"):template.rindex("}")]
    history = [template.replace("ZZZNEWHAMPSHIREWOOD", tag).replace("tff_laws_07", f"tff_laws_{i % 11:02}")
               for i, (tag, _, _) in enumerate(cities)]
    for tag, template_tag in (("ZZZRHONE", spec.PARIS), ("ZZZURAL", "ZZZSYRIA")):
        source = read(ff / f"common/history/countries/{template_tag.lower()}.txt")
        history.append(source[source.index("\tc:"):source.rindex("}")].replace(template_tag, tag))
    enclave_history, fleets = equip_enclaves(world, defs, geo)
    country_history = "COUNTRIES = {\n" + "".join(history) + enclave_history + "}\n"
    files = political_files(roots, ff, world, defs, geo, active, country_history)
    files[COUNTRY_HISTORY] = country_history.encode()
    # All enclaves, including landlocked WMN. Keep this grant independent of fleet subsidies.
    quotas = [f"\tc:{tag} ?= {{ add_modifier = {{ name = ffpa_enclave_migration_quota }} }}"
              for tag in sorted(spec.SURVIVORS)]
    files[ENCLAVE_MIGRATION] = "\n".join(["COUNTRIES = {", *quotas, "}", ""]).encode("utf-8-sig")
    limits = ResourceLimits(roots, ff.resolve(), active, files)
    seed_economy(world, defs, geo, sparse, limits)
    add_production(world, limits)
    files.update({history_path(k): render_history(world, k).encode() for k in ("states", "pops", "buildings")})
    for tag, (start, end) in reversed(tag_spans):
        if tag == spec.PARIS:
            slot = objectives[start:end]
            replacements = b"".join(slot.replace(tag.encode(), t.encode()) for t in spec.REGIMES)
            objectives = objectives[:start] + replacements + objectives[end:]
        elif tag in removed:
            objectives = objectives[:start] + objectives[end:]
        elif tag == "WUY":
            # Append to the survivor card without reformatting the compatibility file.
            objectives = objectives[:end] + objectives[start:end].replace(b"WUY", b"WWA") + objectives[end:]
    files[OBJECTIVES] = bind_opening_art(objectives)
    for st, tags in sparse.items():
        world.lands[st].update(tags)
    # Validate / augment nearby culture coverage against the final borders.
    extend_cultures(world, defs, geo, active)
    changed = {tag: data for tag, data in defs.items() if tag not in removed and data != original.get(tag)}
    rows = [(("REPLACE:" if t in original else "") + t, "=", d) for t, d in sorted(changed.items())]
    files[COUNTRY_DEFS] = ("\n".join(format_fields(rows, 0)) + "\n").encode()
    files[FORMATIONS] = fleets.encode("utf-8-sig")
    for lang, index in (("english", 1), ("simp_chinese", 2)):
        lines = ["l_" + lang + ":"]
        for city in cities:
            lines.extend(f' {city[0]}{suffix}:0 "{city[index]}"' for suffix in ("", "_ADJ"))
            lines.append(f' {city[0]}_FLAVOR_TEXT:0 "$TFF_CITY_FLAVOR_TEXT$"')
        files[Path(f"localization/{lang}/ffpa_opening_countries_l_{lang}.yml")] = ("\n".join(lines) + "\n").encode("utf-8-sig")
        lines = ["l_" + lang + ":"]
        for tag, names in spec.NAMES.items():
            lines.extend(f' {tag}{suffix}:0 "{names[index-1]}"' for suffix in ("", "_ADJ"))
        for tag in ("WWA", *spec.REGIMES):
            group = "survivors" if tag == "WWA" else "state_regimes"
            lines.extend([f' objective_tff_{group}_name_{tag}:0 "#v ${tag}$#!"',
                          f' objective_tff_{group}_desc_{tag}:0 "#lore ${tag}_FLAVOR_TEXT$#!"'])
        files[Path(f"localization/{lang}/replace/zzzz_ffpa_roster_l_{lang}.yml")] = ("\n".join(lines) + "\n").encode("utf-8-sig")
    return files, (removed | {spec.PARIS}) & recommended


def extend_cultures(world, defs, geo, retained):
    # Only use a homeland of the capital or a physically adjoining decentralized
    # state. Explicit local assignments cover enclaves without an adjacent sponsor.
    frontiers = world.land_frontiers(geo, defs)
    for tag in sorted(retained):
        states = frontiers[tag]
        current = defs[tag]["cultures"]
        if not states or any(set(current) & set(world.homelands[s]) for s in states):
            continue
        candidates = [(s != defs[tag]["capital"], i, s, culture)
                      for s in states for i, culture in enumerate(world.homelands[s])
                      if culture not in spec.REMOVE.get(tag, ())]
        assert candidates, tag
        current.append(min(candidates)[-1])


def main():
    args = arguments()
    files, retired_recommendations = compile_opening(args)
    for path, data in files.items():
        dest = ROOT / path
        matches = dest.is_file() and dest.read_bytes().replace(b"\r\n", b"\n") == data.replace(b"\r\n", b"\n")
        if args.check:
            if not matches:
                raise AssertionError(f"regenerate {path}")
        elif not matches:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    print(f"{len(files)} opening files {'match' if args.check else 'written'}; "
          f"{len(spec.NEW)} new cities + WWA + Rhône and Urals; retired recommended tags: {sorted(retired_recommendations)}")


if __name__ == "__main__":
    main()
