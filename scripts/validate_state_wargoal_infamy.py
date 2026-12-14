#!/usr/bin/env python3
"""Evaluate the shipped infamy bands and compare the surrounding 1.15 effects."""
import argparse
from itertools import product
from pathlib import Path

from ai_simulation import calc
from pdx_script import ROOT, entries, mapping, parse


def check(vanilla_paths):
    own = mapping(parse(ROOT / 'common/war_goal_types/ffpa_state_wargoal_infamy.txt'))
    assert set(own) == {'INJECT:conquer_state', 'INJECT:return_state'}
    calibration = {}
    for i, name in enumerate(('conquer_state', 'return_state')):
        rows = list(entries(mapping(own['INJECT:' + name])['infamy']))
        count = 3 if i == 0 else 2
        band = rows[2:2 + count]
        assert [k for k, _, _ in band] == (['min', 'max', 'if'] if i == 0 else ['min', 'max'])
        if vanilla_paths:
            upstream = mapping(mapping(parse(vanilla_paths[i]))[name])['infamy']
            assert rows[:2] + rows[2 + count:] == list(entries(upstream)), name
        assert rows[0] == ('value', '=', '0') and rows[1][0] == 'scope:target_state'
        scope = mapping(rows[1][2])
        assert scope['add'] == 'state_infamy_value'
        assert scope['save_temporary_scope_as'] == ('infamy_ignores_claim' if i == 0 else 'infamy_assumes_claim')
        calibration[name] = [x for row in band for x in row]

    samples = 0
    for pop, vanilla in product((200000, 500000, 1000000, 1500000, 5000000), (1, 3, 5, 8, 10, 12, 30, 100)):
        def cost(name, homeland):
            state = {'scope:target_state.state_population': pop,
                     'scope:target_state': {'is_homeland_of_country_cultures': 'root' if homeland else 'other'}}
            return calc(['value', '=', str(vanilla)] + calibration[name], state)
        foreign = cost('conquer_state', False)
        homeland = cost('conquer_state', True)
        claim = cost('return_state', False)
        assert 2 <= claim <= 5 and abs(homeland * 2 - foreign) < 1e-8
        assert claim < homeland < foreign
        if pop <= 1500000:
            assert 8 <= foreign <= 12 and 4 <= homeland <= 6
        else:
            assert 13 <= foreign <= 15
        samples += 1
    print(f'PASS {samples} native-cost/population scenarios: ordinary 8–12, homeland 4–6, claims 2–5, '
          '5M hubs 13–15 before loyal/rebellious subject modifiers')
    if vanilla_paths:
        print('PASS vanilla 1.15 state valuation, subject modifiers and order preserved in both goals')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('vanilla', nargs='*', type=Path, help='Original conquer_state and return_state files')
    p.add_argument('--game-root', type=Path)
    args = p.parse_args()
    paths = args.vanilla
    if args.game_root:
        paths = [args.game_root / 'common/war_goal_types' / file for file in ('03_conquer_state.txt', '21_return_state.txt')]
    if paths and len(paths) != 2:
        p.error('pass both vanilla files or --game-root')
    check(paths)
