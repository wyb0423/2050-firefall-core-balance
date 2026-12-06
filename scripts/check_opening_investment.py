#!/usr/bin/env python3
"""Evaluate the two opening bonuses on fixtures and price the installed basic recipes offline."""
import argparse
import operator
from pathlib import Path

from check_ai_development import ROOT, calc, entries, mapping, merged, parse

LOG, SHOP = 'building_logging_camp', 'building_tooling_workshop'
FOREST = '"num_potential_resources(bt:building_logging_camp)"'
PEASANTS = '"owner.pop_type_percent_country(pop_type:peasants)"'
BASIC = {'pm_crude_tools', 'pm_automation_disabled', 'pm_manual_data_reporting_heavy_industry'}
COMPARE = {'=': operator.eq, '>': operator.gt, '>=': operator.ge, '<': operator.lt, '<=': operator.le}


def matches(block, scope, triggers, params):
    """Only interpret the trigger forms present in this pilot. Missing numeric fields fail loudly."""
    def expand(name):
        for param, argument in params.items():
            name = name.replace('$' + param + '$', argument)
        return name

    for key, op, value in entries(block):
        key = expand(key)
        if key == 'exists':
            ok = expand(value) in scope
        elif key == 'trigger_if':
            (_, _, limit), *rest = entries(value)
            ok = not matches(limit, scope, triggers, params) or matches(
                [token for clause in rest for token in clause], scope, triggers, params)
        elif key == 'any_scope_state':
            ok = any(matches(value, state, triggers, params) for state in scope[key])
        elif key == 'OR':
            ok = any(matches([k, o, v], scope, triggers, params) for k, o, v in entries(value))
        elif key in ('AND', 'NOT'):
            ok = matches(value, scope, triggers, params) == (key == 'AND')
        elif key in triggers:
            args = mapping(value) if isinstance(value, list) else {}
            ok = matches(triggers[key], scope, triggers, {**params, **args})
        elif key in ('has_modifier', 'has_active_production_method'):
            ok = value in scope[key]
        elif op == '=' and isinstance(value, list):
            ok = matches(value, scope[key], triggers, params)
        else:
            expected = calc(value, scope) if isinstance(value, list) else value
            if isinstance(scope[key], (int, float)):
                expected = float(expected)
            ok = COMPARE[op](scope[key], expected)
        if not ok:
            return False
    return True


def check_sites(roots):
    targets = {LOG, SHOP}
    before = merged(roots, 'buildings', targets)
    after = merged([*roots, ROOT], 'buildings', targets)
    own = mapping(parse(ROOT / 'common/buildings/zzzz_ffpa_opening_investment.txt'))
    assert set(own) == {'INJECT:' + b for b in targets}
    triggers = mapping(parse(ROOT / 'common/scripted_triggers/ffpa_ai_opening_investment.txt'))
    limits = {}
    for b in targets:
        fields = mapping(own['INJECT:' + b])
        assert set(fields) == {'ai_value'} and after[b]['ai_value'] == fields['ai_value']
        base = before[b].get('ai_value', ['value', '=', 'define:NAI|PRODUCTION_BUILDING_BASE_VALUE'])
        *prefix, key, op, bonus = fields['ai_value']
        assert prefix == base and (key, op) == ('if', '=')
        assert list(entries(bonus))[1:] == [('add', '=', '250')]
        limits[b] = mapping(bonus)['limit']

    def check(building, expected, *, year=2050, states=1, ai='yes', startup=True, unemployed=.05,
              peasants=0, price=.16, use=17.5, forest=1, built=0, queued=0, placeholder=False,
              wood_price=.15, wood_supply=0, access=1, sells=1, peer_pms=None):
        owner = {'is_ai': ai, 'num_states': states,
                 'has_modifier': {'tff_startup_income_city_state'} if startup else set()}
        output = {'state_goods_pricier': price, 'state_goods_consumption': use, 'state_goods_production': 10}
        wood = {'state_goods_pricier': wood_price, 'state_goods_production': wood_supply}
        state = {'year': year, 'owner': owner, FOREST: forest, PEASANTS: peasants,
                 'state_unemployment_rate': unemployed, 'market_access': access,
                 'sg:tools': output, 'sg:wood': output if building == LOG else wood,
                 'owner.market.mg:wood': {'market_goods_sell_orders': sells}}
        if built or queued or placeholder:
            state['b:' + building] = {'level_after_queued_constructions': built + queued,
                                      'has_active_production_method': BASIC}
        owner['any_scope_state'] = [state]
        if peer_pms is not None:
            owner['any_scope_state'].append({'b:' + SHOP: {'has_active_production_method': peer_pms}})
        assert matches(limits[building], state, triggers, {}) == expected, (building, state)

    for b in targets:
        check(b, True)
        check(b, True, year=2054, states=2, unemployed=0, peasants=.20, placeholder=True)
        for change in (dict(year=2049), dict(year=2055), dict(states=3), dict(ai='no'),
                       dict(startup=False), dict(unemployed=.049, peasants=.199), dict(price=.15),
                       dict(use=17.499), dict(built=1), dict(queued=1), dict(queued=2)):
            check(b, False, **change)
    check(LOG, False, forest=0)
    check(SHOP, False, access=0)
    check(SHOP, False, sells=0)
    check(SHOP, True, access=0, sells=0, wood_supply=1)
    check(SHOP, False, wood_supply=10, wood_price=.151)
    check(SHOP, True, states=2, peer_pms=BASIC)
    check(SHOP, False, states=2, peer_pms=(BASIC - {'pm_crude_tools'}) | {'pm_steel'})
    print('PASS: both installed ai_value baselines, first-level sites, queues, demand, supply and domestic PM scenarios')


def check_recipes(roots):
    recipes = {LOG: ['pm_simple_forestry', 'pm_no_hardwood', 'pm_no_equipment', 'pm_road_carts',
                     'pm_manual_data_reporting_primary_sector'], SHOP: sorted(BASIC)}
    methods = merged(roots, 'production_methods', {pm for group in recipes.values() for pm in group})
    goods = merged(roots, 'goods', {'wood', 'tools', 'organized_data'})
    prices = {g: float(fields['cost']) for g, fields in goods.items()}
    for b, group in recipes.items():
        value, jobs = 0, 0
        for pm in group:
            mods = mapping(methods[pm].get('building_modifiers', []))
            for key, amount in mapping(mods.get('workforce_scaled', [])).items():
                if key.startswith('goods_') and key.endswith('_add'):
                    _, direction, good = key.removesuffix('_add').split('_', 2)
                    value += {'input': -1, 'output': 1}[direction] * float(amount) * prices[good]
            for key, amount in mapping(mods.get('level_scaled', [])).items():
                if key.startswith('building_employment_') and key.endswith('_add'):
                    jobs += int(amount)
        assert jobs == 5000 and value == {LOG: 605, SHOP: 615}[b], (b, jobs, value)
        print(f'{b}: {jobs} jobs; weekly output less inputs at base prices: '
              f'{value:.0f} fully staffed, {value/2:.1f} half staffed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('game', 'techres', 'firefall', 'compat'):
        parser.add_argument('--' + name + '-root', required=True, type=Path)
    args = parser.parse_args()
    roots = list(vars(args).values())
    for root in roots:
        if not (root / 'common').is_dir():
            parser.error(f'{root}: expected a data root containing common/')
    check_sites(roots)
    check_recipes([*roots, ROOT])
