"""Exercise the active six-law stack and isolated fixtures, without running the game."""
import csv
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import operator
import re

from core_icons import check_icon
from generate_postwar import (LAWS, RATION, COUNCIL, KIND, TENURE, CORPS, CLINIC,
                              destinations, inputs, law_sources, outputs)
from pdx_script import ROOT, entries, mapping, merged, parse, parse_text

COMMON = ROOT / 'common'
VALUES = {**mapping(parse(COMMON / 'script_values/ffpa_postwar.txt')),
          **mapping(parse(COMMON / 'script_values/ffpa_postwar_reforms.txt'))}
TRIGGERS = mapping(parse(COMMON / 'scripted_triggers/ffpa_postwar.txt'))
OPS = {'>=': operator.ge, '>': operator.gt, '<=': operator.le, '<': operator.lt, '=': operator.eq}


def test_value(block, state):
    def read(v):
        if isinstance(v, list):
            return test_value(v, state)
        if v in VALUES:
            return test_value(VALUES[v], state)
        if v in state:
            return state[v]
        return float(v)

    def condition(key, op, v):
        if key in ('OR', 'AND', 'NOT'):
            result = (condition(*row) for row in entries(v))
            return any(result) if key == 'OR' else (not all(result) if key == 'NOT' else all(result))
        if key in ('pop_type_percent_country', 'institution_investment_level'):
            name, (_, cmp, n) = entries(v)
            return OPS[cmp](state[name[2]], float(n))
        if key in ('has_law', 'has_law_or_variant', 'has_technology_researched'):
            return v in state.get(key, set())
        if key == 'calc_true_if':
            first, *conditions = entries(v)
            assert first[:2] == ('amount', '>=')
            return sum(condition(*row) for row in conditions) >= int(first[2])
        if key in ('any_scope_state', 'market'):
            return all(condition(*row) for row in entries(v))
        if key.startswith(('b:', 'mg:', 'ig:')):
            (field, cmp, n), = entries(v)
            assert field in ('ig_clout', 'level', 'market_goods_has_goods_shortage', 'is_powerful', 'is_marginal')
            return key in state and OPS[cmp](state[key], n if n in ('yes', 'no') else float(n))
        if key == 'ffpa_movement_seeks':
            return mapping(v)['LAW'] in state.get('movements', set())
        if key in TRIGGERS:
            return all(condition(*row) for row in entries(TRIGGERS[key])) == (v == 'yes')
        if v in ('yes', 'no'):
            return state[key] == v
        return OPS[op](state[key], read(v))

    value = 0
    for key, op, v in entries(block):
        if key == 'if':
            if all(condition(*row) for row in entries(mapping(v)['limit'])):
                value = test_value(['value', '=', str(value)] + v[3:], state)
        else:
            assert op == '='
            operand = read(v)
            value = {'value': lambda a, b: b, 'add': operator.add, 'subtract': operator.sub,
                     'multiply': operator.mul, 'divide': operator.truediv, 'min': max, 'max': min}[key](value, operand)
    return value


def score(route, **state):
    return test_value(VALUES['ffpa_exit_' + route], state)


def scenarios(laws):
    for food, timber, tools in ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 1), (1, 1, 1)):
        for war in (False, True):
            for peasants in (.54, .55, .68, .75, .7501, .80):
                for spending in (100, 108, 110, 111):
                    for default in (False, True):
                        state = dict(fixed_income=100, fixed_expenses=spending, in_default='yes' if default else 'no',
                                     is_at_war='yes' if war else 'no', **{'pop_type:peasants': peasants})
                        state.update({'mg:' + k: 'yes' if v else 'no'
                                      for k, v in zip(('grain', 'wood', 'tools'), (food, timber, tools))})
                        crisis = food + timber + tools >= 2
                        want = (-20 + 35 * (not war and not crisis) + 40 * (peasants <= .75)
                                + 15 * (peasants < .55) + 20 * (not default and spending <= 110)
                                - 55 * (war and crisis))
                        assert score('interventionism', **state) == want, state
    assert score('technocracy', literacy_rate=.32, bureaucracy=0, **{'ig:ig_intelligentsia': .09}) == 75
    assert score('per_capita_based_taxation', bureaucracy=-1, fixed_expenses=115, fixed_income=100,
                 **{'pop_type:peasants': .70}) == 55
    for law in ('homesteading', 'peasant_proprietorship'):
        assert score(law, is_at_war='no', **{'pop_type:peasants': .72, 'ig:ig_rural_folk': .12}) == 80
    for level in range(1, 9):
        assert score('professional_army', is_at_war='no', is_diplomatic_play_target='no',
                     **{'b:building_barrack': level, 'ig:ig_armed_forces': .09}) == (55 if level >= 4 else 20)
    for tier in (1, 2):
        for available in (5, 8, 9):
            assert score('charitable_health_system', institution_health_system=tier, produced_bureaucracy=100,
                         bureaucracy=available, cached_ai_incorporated_population=2000000,
                         **{'ig:ig_devout': .09}) == (80 if available >= 5 + tier * 3 else 40)
    for key, prior, source in (('tenant_farmers', 2500, TENURE), ('graduated_taxation', 5000, KIND)):
        block = laws['law_' + key]['ai_enact_weight_modifier']
        if str(prior) in str(block[5]):
            assert test_value(block, {}) == prior
            assert test_value(block, dict(has_law={'law_type:' + source}, **{'pop_type:peasants': .7})) == (
                -75 if source == TENURE else -80)


def check_clinics(roots, laws):
    tech = merged(roots, 'technology/technologies')
    cap = 'country_institution_health_system_max_investment_add'
    grants = {key: int(mapping(v['modifier'])[cap]) for key, v in tech.items() if cap in v.get('modifier', [])}
    assert len(grants) == 5 and set(grants.values()) == {1}
    for size in range(6):
        for known in combinations(grants, size):
            offset = test_value(VALUES['ffpa_excess_health_levels'], {'has_technology_researched': set(known)})
            assert size - offset == min(size, 2)
    assert mapping(mapping(parse(COMMON / 'static_modifiers/ffpa_postwar.txt'))['ffpa_clinic_ceiling'])[cap] == '-1'
    effects = mapping(parse(COMMON / 'scripted_effects/ffpa_postwar.txt'))
    refresh = effects['ffpa_set_clinic_ceiling']
    assert refresh[:3] == ['ffpa_clear_clinic_ceiling', '=', 'yes']
    assert mapping(mapping(mapping(refresh)['if'])['add_modifier']) == {
        'name': 'ffpa_clinic_ceiling', 'multiplier': 'ffpa_excess_health_levels'}
    assert 'ffpa_set_clinic_ceiling' in laws[CLINIC]['on_activate']
    assert 'ffpa_clear_clinic_ceiling' in laws[CLINIC]['on_deactivate']
    hook = mapping(parse(COMMON / 'on_actions/ffpa_postwar.txt'))
    assert 'ffpa_clinic_technology' in mapping(hook['on_acquired_technology'])['on_actions']
    assert mapping(hook['ffpa_clinic_technology'])['trigger'] == ['has_law', '=', 'law_type:' + CLINIC]
    assert mapping(laws[CLINIC]['institution_modifier']) == {'state_mortality_mult': '-0.015'}
    levels = ('no', 'basic', 'drugs', 'modern', 'developed', 'advanced')
    pm = merged(roots, 'production_methods', {'pm_serfdom_no'} | {f'pm_{k}_healtcare' for k in levels})
    assert TENURE in pm['pm_serfdom_no']['unlocking_laws']
    allowed = [k for k in levels if CLINIC not in pm['pm_' + k + '_healtcare'].get('disallowing_laws', [])]
    assert allowed == ['basic', 'drugs'] and not pm['pm_basic_healtcare'].get('unlocking_technologies')


def check_opinions(roots):
    final = merged(roots, 'ideologies')
    base = merged(roots[:roots.index(ROOT)], 'ideologies')
    flavor = next((r for r in roots if r.name == '2050-firefall-myflavor'), None)
    tables = [ROOT / 'scripts/postwar_stances.tsv']
    if flavor:
        tables.append(flavor / 'tools/postwar_ideologies.tsv')
    expected = {}
    for table in tables:
        with table.open(encoding='utf-8-sig') as inp:
            for row in csv.DictReader(inp, delimiter='\t'):
                ig = row.pop('ideology')
                for law, opinion in row.items():
                    if opinion != '-':
                        expected[ig, law] = opinion
    actual = {}
    for ig, body in final.items():
        for law, fields in LAWS.items():
            group = mapping(fields)['group']
            if group not in body:
                continue
            stances = mapping(body[group])
            assert law in stances, (ig, group)
            actual[ig, law] = stances.pop(law)
            if ig in base:
                assert stances == mapping(base[ig].get(group, [])), (ig, group)
    assert actual == expected and len(expected) == (359 if flavor else 304)
    assert actual['ideology_populist', CORPS] == 'neutral'
    assert actual['ideology_particularist', CORPS] == 'approve'
    assert actual['ideology_jingoist', CORPS] == 'neutral'
    assert ('ideology_ffpa_global_ig_civil_patriotism', CORPS) not in actual
    return len(actual)


def check_stack(roots):
    laws = merged(roots, 'laws')
    entry_groups = set()
    for key, data in LAWS.items():
        law = laws[key]
        assert law == mapping(data)
        check_icon(roots, key, law)
        entry_groups.add(law['group'])
        for other in law.get('disallowing_laws', []):
            if key != CORPS:
                assert key in laws[other]['disallowing_laws'], other
        cooldown = mapping(mapping(law['on_deactivate'])['set_variable'])
        assert cooldown['years'] == '5' and cooldown['name'] in str(law['ai_will_do'])
    assert len(entry_groups) == 6
    for key, body in laws.items():
        if body['group'] == 'lawgroup_governance_principles' and key != 'law_presidential_republic':
            assert COUNCIL in body.get('disallowing_laws', [])
    assert laws[COUNCIL]['unlocking_laws'] == ['law_presidential_republic']
    assert not any('voting' in k for k in mapping(laws[COUNCIL]['modifier']))
    assert laws[KIND]['group'] == 'lawgroup_taxation'
    for tier, land, sales in zip(('very_low', 'low', 'medium', 'high', 'very_high'),
                                  (.35, .50, .60, .75, .90), (.10, .15, .20, .25, .30)):
        tax = mapping(laws[KIND]['tax_modifier_' + tier])
        assert {k: float(v) for k, v in tax.items()} == {'tax_land_add': land, 'tax_consumption_add': sales}
    assert 'state_peasants_internal_migration_disallowed_bool' not in mapping(laws[TENURE]['modifier'])
    assert [int(mapping(laws[CORPS]['modifier'])['state_building_' + b + '_max_level_add'])
            for b in ('barrack', 'conscription_center')] == [8, 30]
    assert 'level_after_queued_constructions' in str(TRIGGERS['ffpa_barracks_fit'])
    assert 'ffpa_barracks_fit' in str(laws['law_national_militia']['can_enact'])
    assert 'ffpa_corps_to_militia' in str(laws['law_national_militia']['ai_will_do'])
    assert 'ideology:ideology_pacifist' in str(laws['law_national_militia']['ai_will_do'])
    assert 'law_type:' + KIND in str(laws['law_land_based_taxation']['ai_will_do'])
    assert 'law_type:law_consumption_based_taxation' in str(laws['law_land_based_taxation']['ai_will_do'])
    default = merged(roots, 'ai_strategies', {'ai_strategy_default'})['ai_strategy_default']
    for key in ('combat_unit_group_weights', 'conscript_battalion_ratio'):
        assert 'law_type:' + CORPS in str(default[key])
    assert 'law_type:' + CLINIC in str(default['institution_scores'])
    check_clinics(roots, laws)
    scenarios(laws)
    return check_opinions(roots)


def check_profiles(roots):
    # Recompute alternative profiles in memory. Never rewrite a live playset for these tests.
    optional = [r for r in roots if any((r / 'common/laws' / f).exists()
                                       for f in ('kai_taxation.txt', 'bpr_taxation.txt'))]
    for size in range(len(optional) + 1):
        for removed in combinations(optional, size):
            profile = [r for r in roots if r not in removed]
            upstream = merged(law_sources(profile), 'laws')
            patches = destinations(upstream)
            assert len(patches) == 22
            for key, body in patches.items():
                before = upstream[key].get('ai_enact_weight_modifier', ['value', '=', '0'])
                after = body['ai_enact_weight_modifier']
                if before[2] in ('2500', '5000'):
                    assert after[:3] == ['value', '=', '0'] and mapping(after[5])['add'] == before[2]
                else:
                    assert after[:-3] == before, key
                current, = [k for k, v in LAWS.items() if mapping(v)['group'] == upstream[key]['group']]
                assert mapping(after[-1]) == {'limit': ['has_law', '=', 'law_type:' + current],
                                              'add': 'ffpa_exit_' + key[4:]}
            with TemporaryDirectory() as temp:
                for path, text in outputs(profile):
                    assert 'kai_' not in text
                    parsed = mapping(parse_text(text, path))
                    if not removed and optional:
                        assert path.read_bytes() == text.encode('utf-8-sig'), path
                    if path.name == 'zzzz_ffpa_postwar_destinations.txt':
                        for name, block in parsed.items():
                            op, law = name.split(':')
                            expected = patches[law]
                            overlap = {'ai_will_do', 'can_enact'} & expected.keys() & upstream[law].keys()
                            assert op == ('REPLACE' if overlap else 'INJECT'), law
                            if overlap:
                                result = mapping(block)
                                assert result.keys() == upstream[law].keys() | expected.keys()
                                for k in upstream[law].keys() - expected.keys():
                                    assert result[k] == upstream[law][k], (law, k)
                    # Shadow the active playset exports, without editing the working copy.
                    shadow = Path(temp) / path.relative_to(ROOT)
                    shadow.parent.mkdir(parents=True, exist_ok=True)
                    shadow.write_text(text, encoding='utf-8-sig')
                    if path.parent.name in ('laws', 'production_methods', 'ideologies', 'ai_strategies'):
                        final = merged(profile + [Path(temp)], path.parent.name, {k.split(':')[1] for k in parsed})
                        for key, fields in parsed.items():
                            for field, value in mapping(fields).items():
                                assert final[key.split(':')[1]][field] == value, (key, field)
                check_stack(profile + [Path(temp)])
    return 2 ** len(optional)


def main():
    roots, _ = inputs()
    names = []
    for language in ('english', 'simp_chinese'):
        loc = ROOT / 'localization' / language / f'ffpa_postwar_l_{language}.yml'
        assert loc.read_bytes().startswith(b'\xef\xbb\xbf')
        lines = loc.read_text(encoding='utf-8-sig').splitlines()
        assert lines[0] == f'l_{language}:'
        keys = [re.fullmatch(r' (\w+): "[^"]+"', line).group(1) for line in lines[1:]]
        assert len(keys) == len(set(keys)) and set(LAWS) <= set(keys)
        names.append(keys)
    assert names[0] == names[1]
    n = check_stack(roots)
    profiles = check_profiles(roots)
    print(f'PASS: six laws, 22 reform paths, {n} stances, {profiles} AI profiles, 32 clinic combinations')


if __name__ == '__main__':
    main()
