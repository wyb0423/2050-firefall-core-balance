#!/usr/bin/env python3
"""Check opening bonuses on state fixtures and price the installed basic recipes offline."""
import argparse
import operator
from pathlib import Path

from ai_simulation import calc
from pdx_script import ROOT, entries, mapping, merged, parse

LOG, SHOP = 'building_logging_camp', 'building_tooling_workshop'
FISH, COTTON = 'building_fishing_wharf', 'building_cotton_plantation'
TEXTILE, FURNITURE = 'building_textile_mill', 'building_furniture_manufactory'
FARMS = ['building_' + crop + '_farm' for crop in ('rye', 'wheat', 'rice', 'maize', 'millet')]
PEASANTS = '"owner.pop_type_percent_country(pop_type:peasants)"'
PRIMARY = 'pm_manual_data_reporting_primary_sector'
HEAVY = 'pm_manual_data_reporting_heavy_industry'
# First-level recipes, including the data output added by Tech & Res and Firefall.
RECIPES = {
    LOG: ('wood', ['pm_simple_forestry', 'pm_no_hardwood', 'pm_no_equipment', 'pm_road_carts', PRIMARY]),
    SHOP: ('tools', ['pm_crude_tools', 'pm_automation_disabled', HEAVY]),
    FISH: ('fish', ['pm_simple_fishing', 'pm_unrefrigerated', PRIMARY]),
    COTTON: ('fabric', ['default_building_cotton_plantation', 'default_labour', 'pm_road_carts', PRIMARY]),
    TEXTILE: ('clothes', ['pm_handsewn_clothes', 'pm_no_luxury_clothes', 'pm_traditional_looms',
                          'pm_manual_data_reporting_light_industry']),
    FURNITURE: ('furniture', ['pm_handcrafted_furniture', 'pm_no_luxuries', 'pm_automation_disabled', HEAVY]),
}
for farm in FARMS:
    base = 'pm_simple_farming_building_rice_farm' if farm == 'building_rice_farm' else 'pm_simple_farming'
    RECIPES[farm] = ('grain', [base, 'pm_no_secondary', 'pm_tools_disabled', PRIMARY])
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
        elif key in ('any_scope_state', 'any_scope_building'):
            ok = any(matches(value, state, triggers, params) for state in scope[key])
        elif key == 'OR':
            ok = any(matches([k, o, v], scope, triggers, params) for k, o, v in entries(value))
        elif key in ('AND', 'NOT'):
            ok = matches(value, scope, triggers, params) == (key == 'AND')
        elif key in triggers:
            args = mapping(value) if isinstance(value, list) else {}
            ok = matches(triggers[key], scope, triggers, {**params, **args}) == (value != 'no')
        elif key in ('has_modifier', 'has_active_production_method'):
            ok = value in scope[key]
        elif op == '=' and isinstance(value, list):
            ok = matches(value, scope[key], triggers, params)
        else:
            expected = calc([expand(v) for v in value], scope) if isinstance(value, list) else expand(value)
            if isinstance(scope[key], (int, float)):
                expected = float(expected)
            ok = COMPARE[op](scope[key], expected)
        if not ok:
            return False
    return True


def check_sites(roots, gaps):
    targets = set(RECIPES)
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

    def check(building, expected, *, year=2050, states=1, ai='yes', startup='city_state', unemployed=.05,
              peasants=0, price=.16, gap=None, potential=1, land=1, built=0, queued=0, placeholder=False,
              wood_price=.15, fabric_price=.15, wood_supply=0, access=1, sells=1, peer_pms=None,
              grain_levels=0):
        owner = {'is_ai': ai, 'num_states': states,
                 'has_modifier': {'tff_startup_income_' + startup} if startup else set()}
        good, recipe = RECIPES[building]
        output = {'state_goods_pricier': price, 'state_goods_consumption': 10 + (gaps[building] if gap is None else gap),
                  'state_goods_production': 10}
        wood = {'state_goods_pricier': wood_price, 'state_goods_production': wood_supply}
        state = {'year': year, 'owner': owner, f'"num_potential_resources(bt:{building})"': potential,
                 PEASANTS: peasants, 'free_arable_land': land,
                 'state_unemployment_rate': unemployed, 'market_access': access,
                 'sg:wood': wood, 'sg:fabric': {'state_goods_pricier': fabric_price, 'state_goods_production': 1},
                 'owner.market.mg:wood': {'market_goods_sell_orders': sells}, 'sg:' + good: output,
                 'any_scope_building': [{'is_building_group': 'bg_staple_crops',
                                         'level_after_queued_constructions': grain_levels}]}
        if built or queued or placeholder:
            state['b:' + building] = {'level_after_queued_constructions': built + queued,
                                      'has_active_production_method': set(recipe)}
        owner['any_scope_state'] = [state]
        if peer_pms is not None:
            owner['any_scope_state'].append({'b:' + building: {'has_active_production_method': peer_pms}})
        assert matches(limits[building], state, triggers, {}) == expected, (building, state)

    for b in targets:
        for startup in ('city_state', 'state_regime', 'survivor'):
            check(b, True, startup=startup)
        check(b, True, year=2054, states=2, unemployed=0, peasants=.20, placeholder=True)
        for change in (dict(year=2049), dict(year=2055), dict(states=3), dict(ai='no'),
                       dict(startup=None), dict(unemployed=.049, peasants=.199), dict(price=.15),
                       dict(gap=gaps[b]-.001), dict(built=1), dict(queued=1), dict(queued=2)):
            check(b, False, **change)
    for b in (FISH, LOG):
        check(b, False, potential=0)
    for b in (*FARMS, COTTON):
        check(b, False, land=0)
    for b in FARMS:
        check(b, False, grain_levels=1)
    check(SHOP, False, access=0)
    check(SHOP, False, sells=0)
    check(SHOP, True, access=0, sells=0, wood_supply=1)
    check(SHOP, False, wood_supply=10, wood_price=.151)
    for b in (SHOP, TEXTILE, FURNITURE):
        pms = RECIPES[b][1]
        check(b, True, states=2, peer_pms=set(pms))
        check(b, False, states=2, peer_pms=set(pms[1:]))
    for b in (TEXTILE, FURNITURE):
        check(b, False, fabric_price=.151)
    check(FURNITURE, False, wood_price=.151)
    print(f'PASS: {len(targets)} upstream baselines; site, queue, demand, supply and domestic PM scenarios')


def check_recipes(roots):
    methods = merged(roots, 'production_methods', {pm for _, group in RECIPES.values() for pm in group})
    goods = merged(roots, 'goods', {good for good, _ in RECIPES.values()} | {'organized_data'})
    prices = {g: float(fields['cost']) for g, fields in goods.items()}
    gaps = {}
    for b, (product, group) in RECIPES.items():
        value, jobs, output = 0, 0, 0
        for pm in group:
            mods = mapping(methods[pm].get('building_modifiers', []))
            for key, amount in mapping(mods.get('workforce_scaled', [])).items():
                if key.startswith('goods_') and key.endswith('_add'):
                    _, direction, good = key.removesuffix('_add').split('_', 2)
                    value += {'input': -1, 'output': 1}[direction] * float(amount) * prices[good]
                    if direction == 'output' and good == product:
                        output += float(amount)
            for key, amount in mapping(mods.get('level_scaled', [])).items():
                if key.startswith('building_employment_') and key.endswith('_add'):
                    jobs += int(amount)
        assert jobs > 0 and value > 0 and output > 0, (b, jobs, value, output)
        if b in (LOG, SHOP):
            assert jobs == 5000 and value == {LOG: 605, SHOP: 615}[b]
        gaps[b] = output / 4
        print(f'{b}: gap {gaps[b]:g} {product}; {jobs} jobs; weekly output less inputs at base prices '
              f'{value:.0f} fully staffed, {value/2:.1f} half staffed')
    return gaps


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('game', 'techres', 'firefall', 'compat'):
        parser.add_argument('--' + name + '-root', required=True, type=Path)
    args = parser.parse_args()
    roots = list(vars(args).values())
    for root in roots:
        if not (root / 'common').is_dir():
            parser.error(f'{root}: expected a data root containing common/')
    check_sites(roots, check_recipes([*roots, ROOT]))
