"""Compare Core's five infamy choices with the four in the Firefall 1.15 adapter."""
import argparse
from pathlib import Path

from pdx_script import ROOT, entries, mapping, parse


def check(compat):
    folder = Path('common/scripted_effects')
    base = mapping(parse(compat / folder / 'uw_effects.txt'))['uw_start_union_war']
    final = mapping(parse(ROOT / folder / 'ffpa_union_war_effects.txt'))['REPLACE:uw_start_union_war']
    assert len(list(entries(base))) == len(list(entries(final))) == 4
    for (bk, _, b), (fk, _, f), escalation in zip(entries(base), entries(final), ('100', '80', '50', None)):
        assert bk == fk
        prior, choices = list(entries(b)), list(entries(f))
        offset = int(bk != 'else')
        assert prior[:offset] == choices[:offset]
        prior, choices = prior[offset:], choices[offset:]
        assert [k for k, _, _ in choices] == ['if', 'else_if', 'else_if', 'else_if', 'else']
        assert prior[0][0] == 'if' and choices[1][1:] == prior[0][1:] and choices[2:] == prior[1:]
        for (_, _, branch), suffix in zip(choices, ['_tenth', '_quarter', '_half', '_full', '']):
            rule = mapping(branch)
            if suffix:
                assert mapping(rule['limit']) == {'has_game_rule': 'uw_infamy' + suffix}
            assert len(rule) == 1 + bool(suffix)
            expected = {'name': 'union_war', 'type': 'dp_union_war' + suffix,
                        'target_country': 'scope:target_country'}
            if escalation:
                expected['escalation'] = escalation
            if escalation == '100':
                expected['war'] = 'yes'
            assert mapping(rule['create_diplomatic_play']) == expected
            assert len(list(entries(rule['create_diplomatic_play']))) == len(expected)
    print('20 Union War paths verified, including 16 unchanged compatibility-layer branches.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compat-root', required=True, type=Path)
    check(parser.parse_args().compat_root)
