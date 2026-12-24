"""Check both public works chains in the resolved stack and price one fully staffed level."""
import re

from core_icons import check_icon
from generate_opening_rebalance import arguments
from opening_economy import economy_roots
from opening_world import layered_files, read
from pdx_script import ROOT, entries, mapping, merged, parse


GROUP = "bg_ffpa_env_stations"
PROFESSIONS = ("laborers", "machinists", "engineers", "bureaucrats")
TECH = (None, "heavy_machinery", "automated_industrial_robots")
EFFICIENCY = (100, 130, 165)
# Per level: crew, extra laborer mortality, basket at base prices, laborer-equivalent payroll.
TARGETS = {
    "hazmat": [(2000, .20, 200, 2475), (1600, .10, 240, 2450), (1000, .03, 310, 2025)],
    "hydro": [(2500, .03, 120, 2800), (1800, .01, 200, 2400), (1200, 0, 250, 2125)],
}
INPUTS = {
    "hazmat": ("wood fabric", "tools steel explosives electricity", "engines electricity robotics"),
    "hydro": ("wood fabric", "tools engines fertilizer", "electricity engines robotics fertilizer"),
}


def records(roots, folder):
    for path in layered_files(roots, "common/" + folder):
        yield from entries(parse(path))


def station_table(roots, folder, keys):
    """New keys must have one provider. Detect both a shadowed file and later overrides."""
    source = ROOT / "common" / folder / "ffpa_env_stations.txt"
    assert source in layered_files(roots, "common/" + folder), source
    names = [k for k, _, _ in entries(parse(source))]
    assert sorted(names) == sorted(keys), (folder, names)
    actual = [k for k, _, _ in records(roots, folder) if k.split(":")[-1] in keys]
    assert sorted(actual) == sorted(keys), (folder, actual)
    return merged(roots, folder, set(keys))


def labor_costs(roots):
    # Pop colors use hsv { ... }, which is not an ordinary assignment. Only
    # inspect the outer scalar wage_weight, after same-path replacement.
    weights = {}
    for key, _, body in records(roots, "pop_types"):
        name = key.split(":")[-1]
        if name in PROFESSIONS and "wage_weight" in body:
            weights[name] = float(body[body.index("wage_weight") + 2])
    assert set(weights) == set(PROFESSIONS)
    defines = {}
    for path in layered_files(roots, "common/defines"):
        defines.update(re.findall(r"(?m)^\s*(POP_SIZE_PACKAGE|NORMAL_WAGE_RATE_FALLBACK)\s*=\s*([\d.]+)", read(path)))
    assert float(defines["POP_SIZE_PACKAGE"]) == 10_000
    assert float(defines["NORMAL_WAGE_RATE_FALLBACK"]) == 500
    return weights, float(defines["NORMAL_WAGE_RATE_FALLBACK"]) / float(defines["POP_SIZE_PACKAGE"])


def check_access(roots, kind, building, costs):
    fields = building["building_ffpa_env_" + kind + "_station"]
    assert fields["building_group"] == GROUP
    assert fields["production_method_groups"] == ["pmg_ffpa_env_" + kind]
    assert not fields.get("unlocking_technologies") and "should_auto_expand" not in fields
    assert all(fields.get(k, "yes") == "yes" for k in ("buildable", "expandable", "downsizeable"))
    assert fields["has_max_level"] == fields["ignore_stateregion_max_level"] == "yes"
    assert fields["ownership_type"] == "no_ownership" and fields["ai_value"] == "0"
    assert fields["can_build_private"] == ["always", "=", "no"]
    assert int(costs[fields["required_construction"]]) == {"hazmat": 400, "hydro": 200}[kind]
    guard = "ffpa_env_can_build_" + kind
    for site in ("potential", "possible", "can_build_government"):
        assert fields[site] == [guard, "=", "yes"], (kind, site)
    affected_gate = "ffpa_env_affected_" + kind
    gates = merged(roots, "scripted_triggers", {guard, affected_gate, "ffpa_env_active"})
    assert gates["ffpa_env_active"] == {"has_game_rule": "ffpa_env_enabled",
                                       "has_global_variable": "ffpa_env_initialized_v1"}
    assert gates[guard] == {"ffpa_env_active": "yes", affected_gate: "yes", "exists": "owner",
                            "owner": ["NOT", "=", ["is_country_type", "=", "decentralized"]]}, guard
    affected = list(entries(gates[affected_gate]["OR"]))
    expected = {v for k, op, v in affected if (k, op) == ("has_state_trait", "=")}
    assert len(expected) == len(affected) == (5 if kind == "hazmat" else 3)
    modifier = "state_building_ffpa_env_" + kind + "_station_max_level_add"
    # The ceiling is per state, including minority holdings. Regional hazards
    # only unlock sites: adding another +3 there would double the full-state cap.
    traits = merged(roots, "state_traits")
    assert expected <= traits.keys()
    assert all(modifier not in v.get("modifier", []) for v in traits.values())
    providers = [(k, val) for k, _, body in records(roots, "static_modifiers")
                 if modifier in body for field, _, val in entries(body) if field == modifier]
    assert providers == [("INJECT:base_values", "3")], (modifier, providers)
    base = merged(roots, "static_modifiers", {"base_values"})["base_values"]
    assert base[modifier] == "3"
    assert base["state_building_naval_fortification_max_level_add"] == "5"
    assert float(base["unit_recovery_rate_add"]) == .20
    return expected


def check_work_rates(roots):
    # Compare the percentages printed on the methods to the two actual multiplier
    # branches. Neither method should apply the bonus again as a throughput modifier.
    work, = [body for key, _, body in records(roots, "script_values") if key == "ffpa_env_monthly_work"]
    rates = {}
    for key, _, body in entries(work):
        if key not in ("if", "else_if"):
            continue
        branch = mapping(body)
        tests = mapping(branch["limit"]).get("OR", [])
        for test, _, method in entries(tests):
            if test == "has_active_production_method":
                assert method not in rates, method
                rates[method] = float(branch["multiply"]) * 100
    assert rates == {f"pm_ffpa_env_{kind}_{n}": EFFICIENCY[n-1] for kind in TARGETS for n in (2, 3)}, rates


def check_method(kind, index, pm, prices, weights, wage):
    tech = TECH[index]
    assert pm.get("unlocking_technologies", []) == ([tech] if tech else [])
    assert (pm.get("is_default", "no") == "yes") == (index == 0)
    assert not any(k.startswith("unlocking_") and k != "unlocking_technologies" for k in pm)
    assert "state_modifiers" not in pm and "country_modifiers" not in pm
    mods = mapping(pm["building_modifiers"])
    inputs = mapping(mods["workforce_scaled"])
    items = INPUTS[kind][index].split()
    assert set(inputs) == {"goods_input_" + item + "_add" for item in items}
    assert all(float(n) > 0 for n in inputs.values())
    assert pm.get("required_input_goods") == ("electricity" if "electricity" in items else None)
    cost = sum(float(inputs[f"goods_input_{item}_add"]) * prices[item] for item in items)
    jobs = mapping(mods["level_scaled"])
    crew = {p: int(jobs[f"building_employment_{p}_add"]) for p in PROFESSIONS}
    assert len(jobs) == len(crew) and min(crew.values()) > 0
    payroll = sum(crew[p] * weights[p] for p in crew)
    risk = mapping(mods.get("unscaled", []))
    assert set(risk) <= {"building_laborers_mortality_mult"}
    mortality = float(risk.get("building_laborers_mortality_mult", 0))
    actual = (sum(crew.values()), mortality, cost, payroll)
    assert actual == TARGETS[kind][index], (kind, index + 1, actual)
    print(f"{kind} {index+1}: {actual[0]} jobs, laborer mortality +{mortality:.0%}, "
          f"inputs {cost:g}, fallback wages {payroll*wage:.2f}, weekly estimate {cost+payroll*wage:.2f}")


def check_localization(labels, methods):
    for lang in ("english", "simp_chinese"):
        path = ROOT / "localization" / lang / f"ffpa_env_stations_l_{lang}.yml"
        assert path.read_bytes().startswith(b"\xef\xbb\xbf")
        header, *lines = read(path).splitlines()
        assert header == "l_" + lang + ":"
        rows = dict(re.fullmatch(r' (\w+):\d* "([^"]+)"', line).groups() for line in lines)
        assert set(rows) == labels and len(rows) == len(lines), (lang, set(rows) ^ labels)
        for name in methods:
            speed = str(EFFICIENCY[int(name[-1]) - 1]) + "%"
            assert speed in rows[name] and speed in rows[name + "_desc"], (lang, name)
        for value in rows.values():
            assert all(ref in labels for ref in re.findall(r"\$(\w+)\$", value)), (lang, value)


def check(roots):
    groups = station_table(roots, "building_groups", [GROUP])
    parent = merged(roots, "building_groups", {"bg_government"})["bg_government"]
    group = groups[GROUP]
    assert group["parent_group"] == "bg_government" and parent["always_possible"] == "yes"
    assert group["is_government_funded"] == parent["is_government_funded"] == "yes"
    assert group["infrastructure_usage_per_level"] == group["urbanization"] == "0"
    assert group["economy_of_scale"] == group["stateregion_max_level"] == "no"
    assert "should_auto_expand" not in group and "should_auto_expand" not in parent
    buildings = station_table(roots, "buildings", [f"building_ffpa_env_{k}_station" for k in TARGETS])
    caps = station_table(roots, "modifier_type_definitions", [f"state_{key}_max_level_add" for key in buildings])
    for cap in caps.values():
        assert cap == {"decimals": "0", "color": "good", "game_data": ["ai_value", "=", "0"]}
    chains = station_table(roots, "production_method_groups", ["pmg_ffpa_env_" + k for k in TARGETS])
    methods = station_table(roots, "production_methods", [f"pm_ffpa_env_{k}_{n}" for k in TARGETS for n in (1, 2, 3)])
    for key, obj in {**buildings, **methods}.items():
        check_icon(roots, key, obj)
    for obj in buildings.values():
        assert any((root / obj["background"].strip('"')).is_file() for root in roots), obj["background"]
    for obj in chains.values():
        assert any((root / obj["texture"].strip('"')).is_file() for root in roots), obj["texture"]
    costs = {k: v for k, _, v in records(roots, "script_values") if k.startswith("construction_cost_")}
    techs = merged(roots, "technology/technologies", set(TECH[1:]))
    assert [techs[k]["era"] for k in TECH[1:]] == ["era_7", "era_8"]
    goods = set(" ".join(row for chain in INPUTS.values() for row in chain).split())
    prices = {k: float(v["cost"]) for k, v in merged(roots, "goods", goods).items()}
    weights, wage = labor_costs(roots)
    labels = {GROUP, *chains}
    hazards = set()
    for kind in TARGETS:
        current = check_access(roots, kind, buildings, costs)
        assert not hazards.intersection(current)
        hazards.update(current)
        building = f"building_ffpa_env_{kind}_station"
        for key in (building, f"state_{building}_max_level_add"):
            labels.update((key, key + "_desc"))
        chain = chains["pmg_ffpa_env_" + kind]["production_methods"]
        assert chain == [f"pm_ffpa_env_{kind}_{n}" for n in (1, 2, 3)]
        for i, name in enumerate(chain):
            labels.update((name, name + "_desc"))
            check_method(kind, i, methods[name], prices, weights, wage)
    check_localization(labels, methods)
    check_work_rates(roots)
    print(f"PASS: {len(roots)-1} mods, 2 per-state caps, {len(hazards)} hazard gates, "
          f"{len(methods)} production methods and {len(labels)} bilingual keys")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    check(economy_roots(arguments(check_loaded=True)))
