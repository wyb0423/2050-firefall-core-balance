#!/usr/bin/env python3
"""Source merge and formula checks, not an emulation of native AI decisions."""
import argparse
import itertools
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def parse(path):
    return parse_text(path.read_text(encoding='utf-8-sig'), path)


def parse_text(text, path):
    tokens = re.findall(r'#[^\n]*|"(?:\\.|[^"\\])*"|[{}=]|[^\s{}=#"]+|"', text)
    result, stack = [], []
    current = result
    for token in tokens:
        assert token != '"', f'unterminated string in {path}'
        if token.startswith('#'):
            continue
        if token == '{':
            child = []
            current.append(child)
            stack.append(current)
            current = child
        elif token == '}':
            assert stack, path
            current = stack.pop()
        else:
            current.append(token)
    assert not stack, path
    return result


def entries(block):
    i = 0
    while i < len(block):
        key, op = block[i:i+2]
        i += 2
        if op in ('>', '<', '!', '?') and block[i] == '=':
            op += '='
            i += 1
        yield key, op, block[i]
        i += 1


def mapping(block):
    return {key: value for key, op, value in entries(block) if op == '='}


def merged(roots, directory='ai_strategies', targets=None):
    # Resolve same-relative-path shadowing before applying targeted top-level
    # replacements and whole-child-table INJECT operations used by this stack.
    files = {}
    for root in roots:
        for p in sorted((root / 'common' / directory).glob('*.txt')):
            files[p.name] = p
    db = {}
    operations = [(p, key, value) for _, p in sorted(files.items())
                  for key, _, value in entries(parse(p))]
    # Whole-object AI replacements take precedence over field injections.
    # Within a phase keep the VFS filename order (stable sort).
    if directory == 'ai_strategies':
        operations.sort(key=lambda item: 2 if item[1].startswith(('REPLACE:', 'REPLACE_OR_CREATE:'))
                        else 1 if item[1].startswith('INJECT:') else 0)
    for p, key, value in operations:
        mode, sep, target = key.partition(':')
        if targets is not None and (target if sep else key) not in targets:
            continue
        if not sep:
            db[key] = mapping(value)
        elif mode == 'INJECT':
            assert target in db, (p, target)
            db[target].update(mapping(value))
        elif mode in ('REPLACE', 'REPLACE_OR_CREATE'):
            assert mode == 'REPLACE_OR_CREATE' or target in db, (p, target)
            db[target] = mapping(value)
        else:
            raise AssertionError((p, key))
    return db


def condition(block, state):
    result = []
    for key, op, value in entries(block):
        if key in ('OR', 'AND'):
            children = [condition([k, o, v], state) for k, o, v in entries(value)]
            result.append(any(children) if key == 'OR' else all(children))
        elif key == 'NOR':
            result.append(not any(condition([k, o, v], state) for k, o, v in entries(value)))
        elif key in ('any_scope_state', 'any_neighbouring_state'):
            result.append(any(condition(value, s) for s in state[key]))
        elif key == 'NOT':
            result.append(not condition(value, state))
        elif key == 'scope:target_country':
            assert op == '?='
            target = state.get(key)
            result.append(target is not None and condition(value, target))
        elif key == 'exists' and value == 'scope:target_country':
            if state.get(value) is None:
                return False
            result.append(True)
        elif key == 'has_attitude':
            assert mapping(value) == {'who': 'scope:target_country', 'attitude': 'antagonistic'}
            result.append(state['scope:target_country']['antagonistic'])
        elif key == 'has_strategic_adjacency':
            result.append(state[value]['adjacent'])
        elif key == 'scope:target_country.country_rank':
            assert (op, value) == ('<=', 'root.country_rank')
            result.append(state['scope:target_country']['rank'] <= state['rank'])
        elif key in ('owner', 'scope:target_state'):
            result.append(condition(value, state[key]))
        elif key in ('is_country_type', 'is_homeland_of_country_cultures', 'always', 'is_subject_of', 'has_claim_by'):
            result.append(state.get(key, 'yes' if key == 'always' else None) == value)
        elif key == 'ig:ig_industrialists':
            result.append(state['industrialists'])
        elif key == 'exists':
            assert value == 'ig:ig_industrialists'
            result.append(state['industrialists'])
        elif key in ('has_game_rule', 'has_strategy', 'has_law_or_variant', 'has_modifier', 'has_variable', 'has_law'):
            result.append(value in state[key])
        elif key == 'is_ai':
            result.append(state[key] == value)
        else:
            assert op == '>=', (key, op)
            result.append(state[key] >= float(value))
    return all(result)


def calc(block, state):
    result, matched = 0, False
    for key, op, value in entries(block):
        if key == 'desc':
            continue
        if key == 'if':
            matched = condition(mapping(value)['limit'], state)
            if matched:
                result = calc(['value', '=', str(result)] + value[3:], state)
        elif key == 'else':
            if not matched:
                result = calc(['value', '=', str(result)] + value, state)
        else:
            assert op == '=', (key, op)
            v = calc(value, state) if isinstance(value, list) else state[value] if value in state else float(value)
            if key == 'value': result = v
            elif key == 'add': result += v
            elif key == 'subtract': result -= v
            elif key == 'multiply': result *= v
            elif key == 'divide': result /= v
            elif key == 'min': result = max(result, v)
            elif key == 'max': result = min(result, v)
            else: raise AssertionError(key)
    return result


def check_homeland_target(strategy):
    boldness, aggression = strategy['diplomatic_play_boldness'], strategy['aggression']
    conquer = mapping(mapping(strategy['secret_goal_scores'])['conquer'])
    assert next(entries(conquer['trigger'])) == ('exists', '=', 'scope:target_country')
    for absent in ({}, {'scope:target_country': None}):
        assert calc(boldness, absent) == 10 and calc(aggression, absent) == .30
        assert not condition(conquer['trigger'], absent)
        assert calc(conquer['score'], absent) == 500  # No target-dependent bonus.
    target = dict(any_scope_state=[{'has_claim_by': 'root'}], adjacent=True, rank=3, antagonistic=False)
    state = {'scope:target_country': target, 'rank': 3, '"ai_ideological_opinion(scope:target_country)"': 0}
    assert calc(boldness, state) == 60 and calc(aggression, state) == 4.55
    assert calc(conquer['score'], state) == 1250
    target['antagonistic'] = True
    assert calc(aggression, state) == 4.55 * .25
    for field, value in [('is_subject_of', 'root'), ('is_country_type', 'decentralized')]:
        target[field] = value
        assert calc(boldness, state) == 10 and calc(aggression, state) == .30 * .25
        del target[field]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('game', 'techres', 'firefall'):
        p.add_argument('--' + name + '-root', type=Path, required=True)
    p.add_argument('--load-order', type=Path, help='Launcher content_load.json for the full playset')
    p.add_argument('--require-final-institutions', action='store_true')
    args = p.parse_args()
    roots = [args.game_root, args.techres_root, args.firefall_root, ROOT]
    if args.load_order:
        roots = [args.game_root] + [Path(m['path']).resolve() for m in
                                   json.loads(args.load_order.read_text())['enabledMods']]
        assert all(r.is_dir() for r in roots) and ROOT in roots
        assert roots.index(args.techres_root.resolve()) < roots.index(args.firefall_root.resolve()) < roots.index(ROOT)
    split = roots.index(ROOT)
    prefix = roots[:split]
    before, core, after = (merged(group) for group in (prefix, prefix + [ROOT], roots))
    own = mapping(parse(ROOT / 'common/ai_strategies/zzzz_ffpa_ai_development.txt'))
    for target in ('ai_strategy_resource_expansion', 'ai_strategy_industrial_expansion'):
        own_values = mapping(own['REPLACE:' + target])
        assert after[target] == own_values
        for field in own_values.keys() | before[target].keys():
            if target == 'ai_strategy_industrial_expansion' and field == 'goods_stances':
                original = before[target][field]
                assert original[-6::3] == ['space_assets', 'space_assets']
                assert own_values[field] == original[:-3]
                superpower = mapping(original[-1])
                continue
            if field not in ('weight', 'building_group_weights'):
                assert own_values[field] == before[target][field], (target, field)
    default = mapping(own['INJECT:ai_strategy_default'])
    assert set(default) == {'aggression', 'institution_scores', 'wanted_construction_output', 'goods_stances'}
    goods = default['goods_stances']
    assert goods[:-3] == before['ai_strategy_default']['goods_stances']
    assert goods[-3] == 'space_assets' and goods.count('space_assets') == 1
    superpower['trigger'] = ['has_strategy', '=', 'ai_strategy_industrial_expansion'] + superpower['trigger']
    assert mapping(goods[-1]) == superpower
    for field in default:
        assert core['ai_strategy_default'][field] == default[field]
        if field != 'institution_scores':
            assert after['ai_strategy_default'][field] == default[field]
    expected_aggression = list(before['ai_strategy_default']['aggression'])
    base_aggression = default['aggression']
    def update_reachability(block):
        count = 0
        for i, item in enumerate(block):
            if isinstance(item, list):
                count += update_reachability(item)
            elif item == 'can_reach_target_country':
                assert block[i+1:i+3] == ['=', 'yes']
                block[i] = 'can_reach_target_country_to_conquer'
                block[i+2] = ['TARGET_COUNTRY', '=', 'scope:target_country']
                count += 1
        return count
    assert update_reachability(expected_aggression) == 3
    assert base_aggression[:-3] == expected_aggression
    restraint = mapping(base_aggression[-1])
    assert restraint['multiply'] == '0.35'
    referenced = set(re.findall(r"(?:ai_|has_je_)[a-z_]+", str(restraint['limit'])))
    assert referenced == {'ai_conquest_requires_justification', 'has_je_conquest_reason',
                          'ai_has_systemic_conquest_reason', 'ai_has_systemic_subjugation_reason'}
    trigger_file = next(r / 'common/scripted_triggers/00_ai_triggers.txt' for r in reversed(roots)
                        if (r / 'common/scripted_triggers/00_ai_triggers.txt').exists())
    assert referenced <= mapping(parse(trigger_file)).keys()
    political = mapping(default['institution_scores'])
    assert set(political) == set(mapping(before['ai_strategy_default']['institution_scores']))
    for key in ('institution_health_system', 'institution_schools'):
        assert calc(political[key], {}) == 70
    assert calc(political['institution_environmental_policy'], {}) == 10
    for law, project, frontier in itertools.product((False, True), repeat=3):
        state = dict(has_law_or_variant={'law_type:law_frontier_colonization'} if law else set(),
                     has_variable={'ffcs_active_settlement_count_v1'} if project else set(),
                     any_scope_state=[{'any_neighbouring_state': [
                         {'owner': {'is_country_type': 'decentralized'},
                          'is_homeland_of_country_cultures': 'root' if frontier else 'other'}]}])
        assert calc(political['institution_colonial_affairs'], state) == (210 if law and (project or frontier) else 10)
    if after['ai_strategy_default']['institution_scores'] != default['institution_scores']:
        downstream = [r / 'common/ai_strategies/zzzzzz_ffpa_survivor_compact.txt' for r in roots[split+1:]]
        seam = next((p for p in downstream if p.is_file()), None)
        assert seam, 'unidentified downstream institution overlay'
        assert seam.parents[2] == roots[-1], 'recheck the final institution writer'
        preceding = merged(roots[:-1], targets={'ai_strategy_default'})['ai_strategy_default']
        assert preceding['institution_scores'] == default['institution_scores']
        assert not args.require_final_institutions, 'downstream institution_scores masks core'
        collision = mapping(mapping(parse(seam))['INJECT:ai_strategy_default'])['institution_scores']
        assert after['ai_strategy_default']['institution_scores'] == collision
        assert all(calc(v, {}) == 10 for v in mapping(collision).values())
        print('PENDING downstream institution_scores: setting-adapter still supplies flat 10s')
    # Both the colonial injection and the same-path homeland strategy must survive.
    for name in ('zzzz_ffpa_colonial_region_stances.txt', 'uw_homeland_strategies.txt'):
        for key, _, value in entries(parse(ROOT / 'common/ai_strategies' / name)):
            for field, content in mapping(value).items():
                assert core[key.removeprefix('INJECT:')][field] == content
    key = 'ai_strategy_uw_reclaim_homelands'
    strategy = after[key]
    check_homeland_target(strategy)
    changed = {'possible', 'weight', 'diplomatic_play_boldness', 'aggression', 'state_value',
               'secret_goal_scores', 'wargoal_weights', 'wargoal_scores', 'recklessness', 'secret_goal_weights',
               'diplomatic_play_neutrality', 'unacceptable_infamy_level', 'undesirable_infamy_level'}
    assert strategy.keys() == before[key].keys()
    assert all(strategy[k] == before[key][k] for k in strategy.keys() - changed)
    possible = mapping(strategy['possible'])
    assert possible['is_subject'] == 'no' and mapping(possible['NOT']) == {'is_country_type': 'decentralized'}
    assert mapping(possible['OR']) == {'ffpa_has_unowned_settled_homeland': 'yes',
                                       'ffpa_has_unowned_claimed_state': 'yes'}
    for field, value in {'weight': 60, 'aggression': .30, 'recklessness': .10,
                         'diplomatic_play_boldness': 10, 'diplomatic_play_neutrality': 70,
                         'undesirable_infamy_level': 35, 'unacceptable_infamy_level': 75}.items():
        assert float(mapping(strategy[field])['value']) == value
    assert float(mapping(strategy['secret_goal_weights'])['conquer']) == 1
    scores = mapping(strategy['wargoal_scores'])
    for score in (strategy['state_value'], scores['return_state'], scores['conquer_state']):
        first = next(value for field, _, value in entries(score) if field == 'if')
        limit = mapping(mapping(first)['limit'])
        assert mapping(limit['can_reach_target_state_to_conquer']) == {'TARGET_STATE': 'scope:target_state'}
    conquer = mapping(mapping(strategy['secret_goal_scores'])['conquer'])
    assert mapping(mapping(conquer['trigger'])['can_reach_target_country_to_conquer']) == {
        'TARGET_COUNTRY': 'scope:target_country'}
    for literacy, powerful in itertools.product((0, .1, .2, .4, .6, .8, 1), (False, True)):
        state = {'literacy_rate': literacy, 'industrialists': powerful}
        resource = calc(after['ai_strategy_resource_expansion']['weight'], state)
        industry = calc(after['ai_strategy_industrial_expansion']['weight'], state)
        assert 22.5 <= resource <= 37.5 and 30 <= industry <= 55.000001
        assert industry > resource > 0
    # Holding real economic inputs equal yields one target for every country.
    construction = after['ai_strategy_default']['wanted_construction_output']
    text = str(construction)
    assert all(x not in text for x in ('country_rank', 'country_definition', 'geographic_region', 'has_journal_entry', 'mandate_of_heaven'))
    for pool, population, income, traditional, expense, strategy in itertools.product((0, 2500, 3250, 7500, 15000), (100000, 2000000, 10000000), (0, 50000), (False, True), (0, .5, 1), (False, True)):
        state = dict(year=2050, has_modifier=set(), gdp=2000000, investment_pool_income=pool, total_population=population, fixed_income=income,
                     diplomatic_pact_expense_ratio=expense, has_game_rule=set(), is_ai='yes',
                     has_strategy={'ai_strategy_industrial_expansion'} if strategy else set(),
                     has_law_or_variant={'law_type:law_traditionalism'} if traditional else set())
        expected = 10 + max(0, (pool-2500)/750) + min(200, income/5000) + min(100, population/2000000)
        expected += 10 if population >= 2000000 else 0
        expected *= 1.25 if strategy else 1
        expected *= .5 if traditional else 1
        expected = max(2, expected*(1-expense))
        assert abs(calc(construction, state)-expected) < 1e-8
    # Use actual opening history classes and the upstream free construction amounts.
    subsidies = mapping(parse(args.firefall_root / 'common/static_modifiers/tff_startup_construction.txt'))
    for tag in ('ZZZGEORGIA', 'ZZZBUENOSAIRES', 'WPT', 'ZZZYORUBASTATESPORT', 'ZZZQUETTACITY'):
        history = parse(args.firefall_root / ('common/history/countries/' + tag.lower() + '.txt'))
        startup, = [key for key in subsidies if key in str(history)]
        subsidy = float(mapping(subsidies[startup])['country_construction_add'])
        for year in (2050, 2055, 2100, 2150):
            state.update(year=year, has_modifier={startup}, investment_pool_income=15000,
                         fixed_income=50000, total_population=1500000, diplomatic_pact_expense_ratio=0,
                         has_law_or_variant=set(), has_strategy=set())
            actual = calc(construction, state)
            without = calc(construction, dict(state, has_modifier=set()))
            assert abs(actual - without - subsidy*(2150-year)/100) < 1e-8
            assert actual > 10 + subsidy*(2150-year)/100
        for strategy_key in ('ai_strategy_industrial_expansion', 'ai_strategy_resource_expansion'):
            entry = after[strategy_key]
            assert condition(entry['possible'], {'has_law': set()})
            assert calc(entry['weight'], {'literacy_rate': .1, 'industrialists': False}) > 0
    supply = parse(ROOT / 'common/scripted_triggers/ffpa_ai_supply_triggers.txt')
    assert set(mapping(supply)) == {'REPLACE_OR_CREATE:kai_has_high_supply'}
    assert supply[-1][:3] == ['market', '?', '=']
    for root in roots:
        provider = root / 'common/scripted_triggers/kai_scripted_triggers.txt'
        if provider.is_file():
            assert mapping(parse(provider))['kai_has_high_supply'] == supply[-1]
    assert 'mg:$GOODS$' in str(supply) and 'market_goods_cheaper' in str(supply)
    defines = mapping(mapping(parse(ROOT / 'common/defines/zzzz_ffpa_ai_development_defines.txt'))['NAI'])
    base = mapping(mapping(parse(args.game_root / 'common/defines/00_ai.txt'))['NAI'])
    institution_defines = dict(MAX_INSTITUTION_SPENDING_BASE=.04, MAX_INSTITUTION_SPENDING_PER_INSTITUTION=.01,
                              INSTITUTION_CURRENT_INVESTMENT_DIVISOR=.75, MONEY_SPENDING_BUREAUCRACY_DESIRED_THRESHOLD=1.35,
                              MONEY_SPENDING_BUREAUCRACY_EXCESSIVE_THRESHOLD=1.5)
    effective = {}
    files = {}
    for r in roots:
        files.update({path.name: path for path in (r / 'common/defines').glob('*.txt')})
    for _, path in sorted(files.items()):
        for n, _, body in entries(parse(path)):
            if n == 'NAI':
                effective.update(mapping(body))
    assert all(float(effective[k]) == v for k, v in institution_defines.items())
    assert len(defines) == 9
    for key, value in defines.items():
        if key in institution_defines:
            continue
        assert float(base[key]) < float(value) <= 1, key
    # No new timers, state interfaces, forced switching or production changes.
    assert not any(word in str(own) for word in ('set_variable', 'set_strategy', 'activate_production_method', 'every_country'))
    print(f'PASS {len(roots)-1} mods; full economic replacements; 14 literacy, 360 demand, 20 startup and 8 institution scenarios; 9 defines')


if __name__ == '__main__':
    main()
