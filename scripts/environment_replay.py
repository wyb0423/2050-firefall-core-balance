"""Offline evaluator for this module's script subset, not a simulation of the game economy.

Use the shipped effects, triggers and values, including their parameters and scope
changes. Native state attributes and monthly observations are supplied by the tests.
An unknown instruction or field fails rather than silently changing the scenario.
"""
from decimal import Decimal
from functools import lru_cache
import operator
import re

from pdx_script import ROOT, entries, mapping, parse

OPS = {"=": operator.eq, ">": operator.gt, "<": operator.lt, ">=": operator.ge, "<=": operator.le}
PARAM = re.compile(r"\$([A-Z]+)\$")


def definitions(folder):
    db = {}
    for path in (ROOT / "common" / folder).glob("ffpa_env*.txt"):
        for key, op, body in entries(parse(path)):
            assert op == "=" and key not in db, (path, key)
            db[key] = body
    return db


TRIGGERS = definitions("scripted_triggers")
VALUES = definitions("script_values")
EFFECTS = definitions("scripted_effects")
ACTIONS = definitions("on_actions")


@lru_cache(None)
def expand(kind, name, params):
    source = {"trigger": TRIGGERS, "effect": EFFECTS}[kind][name]
    if not params:
        return source
    fields = mapping(params)

    def fill(tokens):
        return [fill(t) if isinstance(t, list) else PARAM.sub(lambda m: fields[m[1]], t) for t in tokens]
    return fill(source)


def station(track, level=1, pm=1, staff=1, shortage=False, queued=0):
    return dict(level=level, occupancy=Decimal(str(staff)), pm=f"pm_ffpa_env_{track}_{pm}",
                building_has_goods_shortage=shortage, is_under_construction=queued > 0,
                level_after_queued_constructions=level + queued, can_queue_building_levels=3-level-queued)


def country(**overrides):
    attrs = dict(is_ai=False, is_country_type="recognized", in_default=False, is_construction_paused=False,
                 construction_queue_num_queued_government_levels=0, is_at_war=False, has_modifier=set(),
                 fixed_income=24000, fixed_expenses=18000, net_total_income=4000, gold_reserves=40000,
                 ffpa_critical_shortage=False, states=[], journals=set(), orders=[], notices=[])
    attrs["modifier:country_construction_add"] = 30
    attrs.update(overrides)
    return attrs


def holding(region, owner, **attrs):
    state = dict(state_region=region, owner=owner, controller=owner, state_population=500000,
                 is_capital=False, state_has_building_levels=5, average_sol=12, **attrs)
    # Supply the native government validation result independently of traits.
    state.setdefault("can_construct_building", {"building_ffpa_env_hazmat_station",
                                                "building_ffpa_env_hydro_station"})
    region["states"].append(state)
    owner["states"].append(state)
    return state


def region():
    return dict(states=[], traits=set())


class Replay:
    def __init__(self, enabled=True):
        self.world = {}
        self.countries = []
        self.regions = []
        self.local = {}
        self.enabled = enabled

    def value(self, s, expr):
        if not isinstance(expr, list):
            if expr in VALUES:
                return self.value(s, VALUES[expr])
            if expr == "num_states":
                return len(s["states"])
            if expr == "net_fixed_income":
                return s["fixed_income"] - s["fixed_expenses"]
            if expr.startswith("local_var:"):
                return self.local[expr[10:]]
            if expr.startswith("global_var:"):
                return self.world[expr[11:]]
            if expr.startswith("var:"):
                return s[expr[4:]]
            if expr in s:
                return s[expr]
            return Decimal(expr)
        result = Decimal(0)
        for key, arg in self.branch(s, expr):
            if key == "every_scope_state":
                for state in s["states"]:
                    limits = mapping(arg).get("limit", [])
                    if self.check(state, limits):
                        result += self.value(state, arg)
            elif key in ("value", "add", "subtract", "multiply", "divide", "max", "min"):
                x = self.value(s, arg)
                result = {"value": lambda a, b: b, "add": operator.add, "subtract": operator.sub,
                          "multiply": operator.mul, "divide": operator.truediv,
                          "min": max, "max": min}[key](result, x)
            else:
                raise AssertionError(("value", key))
        return result

    def test(self, s, key, op, rhs):
        if key in ("OR", "AND", "NOT", "NOR"):
            ok = self.check(s, rhs, any if key in ("OR", "NOR") else all)
            return not ok if key in ("NOT", "NOR") else ok
        if key == "trigger_if":
            return not self.check(s, mapping(rhs)["limit"]) or self.check(s, rhs)
        if key in TRIGGERS:
            block = expand("trigger", key, tuple(rhs) if isinstance(rhs, list) else ())
            return self.check(s, block) == (rhs != "no")
        if key == "exists":
            return rhs in s
        if key == "any_scope_state":
            return any(self.check(state, rhs) for state in s["states"])
        if key.startswith("b:") or key == "owner":
            return self.check(s[key], rhs)
        if key == "controller":
            return s.get(key) is s[rhs]
        if key == "has_state_trait":
            return rhs in s["state_region"]["traits"]
        if key == "has_variable":
            return rhs in s
        if key == "has_global_variable":
            return rhs in self.world
        if key == "has_game_rule":
            return self.enabled == (rhs == "ffpa_env_enabled")
        if key == "has_active_production_method":
            return rhs == s["pm"]
        if key == "can_construct_building":
            return rhs in s[key]
        if key == "can_queue_building_levels":
            return s[key] >= self.value(s, rhs)
        if key == "can_activate_production_method":
            return mapping(rhs)["production_method"] not in s.get("locked", set())
        if key == "has_journal_entry":
            return rhs in s["journals"]
        if key == "has_modifier":
            return rhs in s[key]
        if key == "is_country_type":
            return rhs == s[key]
        if rhs in ("yes", "no"):
            return s[key] == (rhs == "yes")
        return OPS[op](self.value(s, key), self.value(s, rhs))

    def check(self, s, body, combine=all):
        return combine(self.test(s, k, op, v) for k, op, v in entries(body) if k != "limit")

    def branch(self, s, body):
        matched = False
        for k, _, v in entries(body):
            if k in ("if", "else_if", "else"):
                if k == "if":
                    matched = False
                if not matched and (k == "else" or self.check(s, mapping(v)["limit"])):
                    matched = True
                    yield from self.branch(s, v)
            elif k != "limit":
                yield k, v

    def fire(self, hook, s=None):
        if s is None:
            s = self.world
        self.local = {}
        for name in mapping(ACTIONS[hook])["on_actions"]:
            event = mapping(ACTIONS[name])
            if self.check(s, event["trigger"]):
                self.run(s, event["effect"])

    def run(self, s, body):
        for k, v in self.branch(s, body):
            if k in EFFECTS:
                self.run(s, expand("effect", k, tuple(v) if isinstance(v, list) else ()))
            elif k.startswith("s:"):
                self.run(self.world[k], v)
            elif k in ("owner", "state_region") or k.startswith("b:"):
                self.run(s[k], v)
            elif k == "every_in_global_list":
                assert mapping(v)["variable"] == "ffpa_env_regions_v1"
                for item in self.regions:
                    self.run(item, v)
            elif k == "every_country":
                for owner in self.countries:
                    self.run(owner, v)
            elif k == "every_scope_state":
                for state in s["states"]:
                    if self.check(state, mapping(v).get("limit", [])):
                        self.run(state, v)
            elif k == "ordered_scope_state":
                data = mapping(v)
                assert data["position"] == "0" and data["check_range_bounds"] == "no"
                eligible = [q for q in s["states"] if self.check(q, data["limit"])]
                if eligible:
                    best = max(eligible, key=lambda q: self.value(q, data["order_by"]))
                    self.run(best, v)
            elif k in ("limit", "variable", "save_scope_as", "order_by", "position", "check_range_bounds"):
                continue
            elif k == "add_to_global_variable_list":
                assert mapping(v) == {"name": "ffpa_env_regions_v1", "target": "this"}
                self.regions.append(s)
            elif k == "add_state_trait":
                assert v not in s["traits"]
                s["traits"].add(v)
            elif k == "remove_state_trait":
                s["traits"].remove(v)
            elif k == "remove_variable":
                del s[v]
            elif k == "clamp_variable":
                row = mapping(v)
                s[row["name"]] = min(Decimal(row["max"]), max(Decimal(row["min"]), s[row["name"]]))
            elif k.startswith(("set_", "change_")) and k.endswith("variable"):
                dest = self.local if "local" in k else self.world if "global" in k else s
                if isinstance(v, list):
                    a = mapping(v)
                    if "add" in a:
                        dest[a["name"]] += self.value(s, a["add"])
                    else:
                        dest[a["name"]] = self.value(s, a["value"])
                else:
                    dest[v] = True
            elif k == "add_journal_entry":
                s["journals"].add(mapping(v)["type"])
            elif k == "remove_building":
                del s["b:" + v]
            elif k == "create_building":
                a = mapping(v)
                s["b:" + a["building"]] = station(a["building"].split("_")[-2], int(a["level"]), staff=0)
            elif k == "activate_production_method":
                a = mapping(v)
                s["b:" + a["building_type"]]["pm"] = a["production_method"]
            elif k == "post_notification":
                s["notices"].append(v)
            elif k == "start_building_construction":
                s["owner"]["orders"].append((s, v))
            else:
                raise AssertionError(("effect", k))
