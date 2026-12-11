"""Lossless readers for the repeated effects in Firefall's opening history."""
from collections import Counter, defaultdict
from pathlib import Path
import re

import numpy as np
from PIL import Image

from check_ai_development import entries, mapping, parse

ROOT = Path(__file__).resolve().parents[1]
SPARSE_FILE = "common/history/states/zzzz_ffpa_sparse_survivor_borders.txt"
RESOURCES = ("building_iron_mine", "building_coal_mine", "building_logging_camp", "building_fishing_wharf")


def read(path):
    return path.read_text(encoding="utf-8-sig")


def history_path(kind):
    return Path("common/history") / kind / ("00_" + kind + ".txt")


def layered_files(roots, folder):
    paths = {}
    for root in roots:
        paths.update({p.name: p for p in (root / folder).glob("*.txt")})
    return [paths[key] for key in sorted(paths)]


def read_defs(root):
    return {tag: mapping(body) for tag, _, body in entries(parse(
        root / "common/country_definitions/tff_countries.txt"))}


def province(value):
    return value.strip('"').upper().replace("X", "x")


class Geography:
    def __init__(self, game, firefall, compat, map_roots=None):
        self.hubs = {}
        self.provinces = {}
        self.prime, self.impassable, self.resources = {}, {}, {}
        # Alaska's farm hub is the sole downstream map overlay.
        for path in layered_files(map_roots or [firefall, compat, ROOT], "map_data/state_regions"):
            for state, _, body in entries(parse(path)):
                fields = mapping(body)
                if "provinces" in fields:
                    self.provinces[state] = set(map(province, fields["provinces"]))
                    self.prime[state] = set(map(province, fields.get("prime_land", [])))
                    self.impassable[state] = set(map(province, fields.get("impassable", [])))
                    capped = mapping(fields.get("capped_resources", []))
                    resources = {b: int(capped.get(b, 0)) for b in RESOURCES}
                    for field, _, row in entries(body):
                        if field == "resource":
                            deposit = mapping(row)
                            name = deposit["type"].strip('"')
                            if name in resources:
                                resources[name] += int(deposit.get("amount", 0)) + int(deposit.get("discovered_amount", 0))
                    self.resources[state] = resources
                    self.hubs[state] = {k: province(fields[k]) for k in
                                        ("city", "mine", "farm", "wood", "port") if k in fields}
        self.region = {}
        for path in layered_files([game, firefall, compat], "common/strategic_regions"):
            for region, _, body in entries(parse(path)):
                self.region.update({s: region.removeprefix("region_")
                                    for s in mapping(body).get("states", [])})

        # Four-neighbour pixel edges, including the antimeridian. Sea starts and
        # lakes come from default.map. Strait links count for settlement only.
        with Image.open(game / "map_data/provinces.png") as picture:
            rgb = np.asarray(picture.convert("RGB"), dtype=np.uint32)
        ids = rgb[:, :, 0] << 16 | rgb[:, :, 1] << 8 | rgb[:, :, 2]
        del rgb
        self.width = ids.shape[1]
        colors, first = np.unique(ids, return_index=True)
        names = {int(v): f"x{v:06X}" for v in colors}
        self.position = {names[int(v)]: divmod(int(i), self.width)
                         for v, i in zip(colors, first)}
        self.edges = defaultdict(set)
        for left, right in ((ids[:, :-1], ids[:, 1:]), (ids[:-1], ids[1:]),
                            (ids[:, :1], ids[:, -1:])):
            mask = left != right
            pairs = left[mask].astype(np.uint64) << 24 | right[mask]
            for pair in map(int, np.unique(pairs)):
                a, b = names[pair >> 24], names[pair & 0xffffff]
                self.edges[a].add(b)
                self.edges[b].add(a)
        self.seas = {province(x) for x in mapping(parse(game / "map_data/default.map"))["sea_starts"]}
        self.straits = defaultdict(set)
        import csv
        with (game / "map_data/adjacencies.csv").open(encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream, delimiter=";"):
                if row["Type"].strip().lower() == "sea" and not row["adjacency_rule_name"].strip():
                    a, b = province(row["From"]), province(row["To"])
                    self.straits[a].add(b)
                    self.straits[b].add(a)

    def has_sea_coast(self, state, land):
        return any(self.edges[p] & self.seas for p in land - self.impassable[state])

    def distance(self, a, b):
        y, x = self.position[a]
        yy, xx = self.position[b]
        dx = abs(x - xx)
        return min(dx, self.width - dx) ** 2 + (y - yy) ** 2


class History:
    def __init__(self, root=None):
        self.lands = defaultdict(dict)
        self.homelands = defaultdict(list)
        self.pops = defaultdict(Counter)
        self.buildings = defaultdict(list)
        if root is not None:
            for kind in ("states", "pops", "buildings"):
                self.load(root / history_path(kind), kind)

    def load(self, path, kind):
        outer = mapping(parse(path))
        assert set(outer) == {kind.upper()}, path
        for state_key, _, body in entries(outer[kind.upper()]):
            assert state_key.startswith("s:STATE_")
            state = state_key[2:]
            for key, _, value in entries(body):
                if key == "create_state":
                    fields = mapping(value)
                    assert set(fields) == {"country", "owned_provinces"}
                    tag = fields["country"].removeprefix("c:")
                    land = [province(p) for p in fields["owned_provinces"]]
                    assert len(set(land)) == len(land) and tag not in self.lands[state]
                    self.lands[state][tag] = set(land)
                elif key == "add_homeland":
                    self.homelands[state].append(value.removeprefix("cu:"))
                else:
                    assert key.startswith("region_state:")
                    tag = key.split(":")[1]
                    for effect, _, data in entries(value):
                        if kind == "pops":
                            assert effect == "create_pop"
                            attrs = mapping(data)
                            size = int(attrs.pop("size"))
                            self.pops[state, tag][tuple(attrs.items())] += size
                        else:
                            assert kind == "buildings" and effect == "create_building"
                            self.buildings[state, tag].append(data)

    def owners(self):
        owners = {}
        for state, tags in self.lands.items():
            for tag, land in tags.items():
                for p in land:
                    assert p not in owners, (p, state, tag, owners.get(p))
                    owners[p] = state, tag
        return owners

    def land_frontiers(self, geo, defs):
        owners = self.owners()
        targets = defaultdict(set)
        for p, (state, tag) in owners.items():
            if defs[tag]["country_type"] != "recognized":
                continue
            for n in geo.edges[p] | geo.straits[p]:
                if n in owners:
                    other_state, other = owners[n]
                    if defs[other]["country_type"] == "decentralized":
                        targets[tag].add(other_state)
        return targets


def format_fields(fields, indent):
    """Format ordered Paradox assignments or a literal list."""
    tab = "\t" * indent
    lines = []
    for key, op, value in fields:
        if isinstance(value, dict):
            value = [part for k, v in value.items() for part in (k, "=", v)]
        if isinstance(value, list) and "=" in value:
            lines.append(f"{tab}{key} {op} {{")
            lines.extend(format_fields(entries(value), indent + 1))
            lines.append(tab + "}")
        elif isinstance(value, list):
            if len(value) <= 12:
                lines.append(f"{tab}{key} {op} {{ {' '.join(value)} }}")
            else:
                lines.append(f"{tab}{key} {op} {{")
                for index in range(0, len(value), 12):
                    lines.append(tab + "\t" + " ".join(value[index:index+12]))
                lines.append(tab + "}")
        else:
            lines.append(f"{tab}{key} {op} {value}")
    return lines


def render_history(world, kind):
    lines = [kind.upper() + " = {"]
    for state, lands in sorted(world.lands.items()):
        rows = []
        if kind == "states":
            rows.extend(("create_state", "=", {"country": "c:" + tag, "owned_provinces": sorted(land)})
                        for tag, land in sorted(lands.items()) if land)
            rows.extend(("add_homeland", "=", "cu:" + c) for c in world.homelands[state])
        else:
            for tag in sorted(lands):
                if kind == "pops":
                    effects = [("create_pop", dict(attrs, size=str(size)))
                               for attrs, size in sorted(world.pops[state, tag].items()) if size]
                else:
                    effects = [("create_building", b) for b in world.buildings[state, tag]]
                if effects:
                    rows.append(("region_state:" + tag, "=", [part for key, val in effects
                                                              for part in (key, "=", val)]))
        if rows:
            lines.extend(("", "\ts:" + state + " = {"))
            lines.extend(format_fields(rows, 2))
            lines.append("\t}")
    return "\n".join(lines + ["}", ""])


def distribute(counts, target):
    """Largest remainder allocation with deterministic ties and an exact total."""
    total = sum(counts.values())
    assert total > 0 and target >= 0
    scaled = Counter({k: v * target // total for k, v in counts.items()})
    order = sorted(counts, key=lambda k: (-(counts[k] * target % total), k))
    for key in order[:target - sum(scaled.values())]:
        scaled[key] += 1
    return +scaled
