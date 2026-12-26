"""Exercise live environmental journal counters, owner changes and player orders offline."""
import re

from core_icons import check_icon
from environment_replay import EFFECTS, Replay, country, holding, region, station
from generate_opening_rebalance import arguments
from opening_economy import economy_roots
from opening_world import layered_files, read
from pdx_script import ROOT, entries, mapping, parse

JE = 'je_ffpa_env_journal'
PREFIX = 'ffpa_env_journal_'
TRACKS = ('hazmat', 'hydro')
CATEGORIES = ('active', 'queued', 'available', 'paused')
HAZARDS = ('state_trait_ffpa_env_nuclear_ruins', 'state_trait_ffpa_env_irrigation_decay')
COMMON = ROOT / 'common'


def journal(folder):
    return mapping(parse(COMMON / folder / 'ffpa_env_journal.txt'))


VALUES = journal('script_values')


def check_scenarios():
    sim = Replay()
    player = country(is_player=True, construction_queue_num_queued_government_levels=1,
                     construction_queue_government_duration=25)
    raw = journal('journal_entries')[JE]
    je = mapping(raw)
    assert je['group'] == 'je_group_historical_content' and je['transferable'] == 'no'
    assert [v for k, _, v in entries(raw) if k == 'scripted_button'] == [PREFIX + 'build_' + t for t in TRACKS]
    outcome = mapping(je['outcome'])
    assert set(outcome['flags']) == {'hidden', 'invalid_outcome'} and 'effect' not in outcome
    refresh = EFFECTS['ffpa_env_refresh_journal']
    create = mapping(mapping(refresh)['if'])
    assert mapping(create['add_journal_entry']) == {'type': JE}

    def pulse(adding, ending):
        assert sim.check(player, create['limit']) == adding
        sim.run(player, refresh)
        close = JE in player['journals'] and sim.check(player, outcome['trigger'])
        assert close == ending
        if close:
            player['journals'].remove(JE)

    # The first state is shared by both tracks. The other cases include an occupied
    # site, a vacant station, both forms of queued level and a clean state.
    sim.world['ffpa_env_initialized_v1'] = True
    pulse(False, False)
    for traits in (HAZARDS, HAZARDS[:1], HAZARDS[:1], HAZARDS[1:], HAZARDS[1:], HAZARDS, ()):
        area = region()
        area['traits'].update(traits)
        holding(area, player)
    free, busy, queued, building, idle, occupied, clean = player['states']
    occupied['controller'] = country()
    keys = [f'b:building_ffpa_env_{t}_station' for t in TRACKS]
    busy[keys[0]] = station('hazmat', queued=1)
    queued[keys[0]] = dict(station('hazmat', level=0, queued=1), is_under_construction=False)
    building[keys[1]] = dict(station('hydro', level=0), is_under_construction=True)
    idle[keys[1]] = station('hydro', level=2, staff=0)
    sim.enabled = False
    pulse(False, False)
    sim.enabled = True
    del sim.world['ffpa_env_initialized_v1']
    pulse(False, False)
    sim.world['ffpa_env_initialized_v1'] = True
    player['is_country_type'] = 'decentralized'
    pulse(False, False)
    player['is_country_type'] = 'recognized'
    pulse(True, False)
    pulse(False, False)
    # The banner counts the union. Shared sites still belong in both lists.
    affected = [{i for i, s in enumerate(player['states'])
                 if sim.value(s, f'{PREFIX}{t}_phase') > 0} for t in TRACKS]
    assert affected == [{0, 1, 2, 5}, {0, 3, 4, 5}]
    assert len(affected[0] & affected[1]) == 2
    assert sim.value(player, PREFIX + 'total') == len(affected[0] | affected[1]) == 6
    # Verify each named row, not just totals that would also match swapped labels.
    phases = ([3, 1, 2, 0, 0, 4, 0], [3, 0, 0, 2, 4, 4, 0])
    for t, key, rows in zip(TRACKS, keys, phases):
        def count(name):
            return sim.value(player, f'{PREFIX}{t}_{name}')

        phase = f'{PREFIX}{t}_phase'
        assert [sim.value(s, phase) for s in player['states']] == rows
        expected = [rows.count(i) for i in range(1, 5)]
        assert [count(k) for k in CATEGORIES] == expected
        assert count('total') == sum(expected) and count('waiting') == sum(expected[1:])
        button = mapping(journal('scripted_buttons')[PREFIX + 'build_' + t])
        assert mapping(button['cooldown']) == {'days': '30'}
        assert mapping(button['ai_chance']) == {'value': '0'} and 'autocomplete' not in button
        effect = mapping(button['effect'])
        assert set(effect) == {'custom_tooltip', 'hidden_effect'}

        def possible():
            checks = list(entries(button['possible']))
            assert len(checks) == 2
            assert all(k == 'custom_tooltip' and block[0] == 'text' for k, _, block in checks)
            return all(sim.check(player, block[3:]) for _, _, block in checks)

        def order(*sites):
            player['orders'].clear()
            sim.run(player, effect['hidden_effect'])
            assert len(player['orders']) == len(sites)
            for (target, kind), state in zip(player['orders'], sites):
                assert target is state and kind == key[2:]

        for field, blocked in [('is_player', False), ('in_default', True),
                               ('is_construction_paused', True), ('construction_queue_government_duration', 26)]:
            prior, player[field] = player[field], blocked
            assert not possible()
            order()
            player[field] = prior
        assert possible()  # nonempty government queue, 25 weeks
        # A native refusal can affect one building only. Never drop the site
        # from the hazard total, or let a stale click bypass the refusal.
        free['can_construct_building'].remove(key[2:])
        assert not possible()
        order()
        assert sim.value(free, phase) == 4 and count('available') == 0
        assert count('paused') == expected[3] + 1 and count('total') == sum(expected)
        other = 'hydro' if t == 'hazmat' else 'hazmat'
        assert sim.value(free, f'{PREFIX}{other}_phase') == 3
        free['can_construct_building'].add(key[2:])
        assert possible() and count('available') == 1
        # The estimator is unavailable at zero speed. Removing the field makes
        # even a discarded read fail instead of conflating an error with 0 weeks.
        duration = player.pop('construction_queue_government_duration')
        for levels in (1, 0):
            player['construction_queue_num_queued_government_levels'] = levels
            player['modifier:country_construction_add'] = 0
            assert not possible()
            order()
        player['modifier:country_construction_add'] = 30
        assert possible()  # no public orders yet, no estimate needed
        order(free)
        player['construction_queue_num_queued_government_levels'] = 1
        player['construction_queue_government_duration'] = duration
        free[key] = station(t, level=0, queued=1)
        assert count('queued') == 2 and count('available') == 0
        assert not possible()
        order()  # stale click
        free[key] = station(t, level=0)  # cancelled manually
        assert count('available') == 1
        enemy, occupied['controller'] = occupied['controller'], player
        order(free, occupied)
        occupied['controller'] = enemy
    player['states'] = [clean]
    pulse(False, True)
    player['states'] = [free]
    pulse(True, False)
    pulse(False, False)
    player['states'] = []
    pulse(False, True)


def check_transfer_timing():
    # A revolutionary government can own a state before its CountryAI exists.
    # Catch duplicate effects even though Replay normally stores a set.
    class Journals(set):
        def add(self, key):
            assert key not in self
            super().add(key)

    for hook in ('on_state_owner_change', 'on_state_created'):
        sim = Replay()
        sim.world.update(ffpa_env_initialized_v1=True, ffpa_env_month_v1=0)
        successor = country(is_ai=True, journals=Journals())
        area = region()
        sim.regions.append(area)
        sim.countries.append(successor)
        area['traits'].add('state_trait_ffpa_env_petrochem_toxic')
        progress = 'ffpa_env_petrochem_toxic_v1'
        area[progress] = 11
        state = holding(area, successor)
        key = 'b:building_ffpa_env_hazmat_station'
        state[key] = station('hazmat', level=5, pm=2)
        sim.fire(hook, state)
        assert not successor['journals'], hook
        assert state[key]['level'] == 3 and state[key]['pm'].endswith('_2')
        assert area[progress] == 11
        for _ in range(2):
            sim.fire('on_monthly_pulse')
            assert successor['journals'] == {JE}


def check_interface(roots):
    for folder in ('journal_entries', 'scripted_buttons', 'scripted_effects', 'scripted_triggers', 'script_values'):
        paths = layered_files(roots, 'common/' + folder)
        assert COMMON / folder / 'ffpa_env_journal.txt' in paths
        owned = journal(folder)
        names = [k for p in paths if 'ffpa_env_' in read(p)
                 for k, _, _ in entries(parse(p)) if k.split(':')[-1] in owned]
        assert sorted(names) == sorted(owned), (folder, names)
    je = mapping(journal('journal_entries')[JE])
    widget = mapping(je['widget'])
    assert widget['container'] == '"custom_widget_container_2"'
    hosts = []
    for root in roots:
        for name in ('journal_entry.gui', 'com_gui_journal_entry.gui'):
            path = root / 'gui' / name
            if path.is_file():
                host = read(path)
                button_anchor = host.index('datamodel = "[JournalEntry.GetScriptedButtons]"')
                assert host.index('name = ' + widget['container']) < button_anchor
                assert 'datamodel_wrap = 2' in host and 'size = { 260 60 }' in host
                hosts.append(name)
    assert 'journal_entry.gui' in hosts
    check_icon(roots, JE, je)
    gui_path = widget['gui'].strip('"')
    assert [r for r in roots if (r / gui_path).exists()] == [ROOT]
    parse(ROOT / gui_path)  # balanced braces and quoted expressions
    gui = read(ROOT / gui_path)
    assert 'name = ' + widget['name'] in gui and '[JournalEntry.GetCountry]' in gui
    assert '[Country.AccessStates]' in gui and '[State.GetName]' in gui and 'multiline = yes' in gui
    assert 'custom_widget_container_buttons' not in gui and 'ComJournal' not in gui
    assert gui.count('ffpa_env_journal_names = {') == 10 and 'ignoreinvisible = yes' in gui
    for t in TRACKS:
        section = gui.split(f'{PREFIX}{t}_total_count"', 1)[1].split('ffpa_env_journal_count =', 1)[0]
        assert section.count('ffpa_env_journal_names = {') == 1
        assert f"GreaterThan_CFixedPoint(State.MakeScope.ScriptValue('{PREFIX}{t}_phase'), '(CFixedPoint)0')" in section
        for index, category in enumerate(CATEGORIES, 1):
            section = gui.split(f'{PREFIX}{t}_{category}_count"', 1)[1].split('ffpa_env_journal_count =', 1)[0]
            assert f"ScriptValue('{PREFIX}{t}_phase'), '(CFixedPoint){index}')" in section

    labels = set(re.findall(r'(?:text|tooltip) = "(ffpa_env_journal_\w+)"', gui))
    labels.update([JE, JE + '_status', JE + '_reason', mapping(je['outcome'])['conclusion_desc']])
    labels.update(re.findall(r'\b(?:name|desc|text|custom_tooltip) = (ffpa_env_journal_\w+)',
                             read(COMMON / 'scripted_buttons/ffpa_env_journal.txt')))
    for lang in ('english', 'simp_chinese'):
        folder = ROOT / 'localization' / lang
        loc = folder / f'ffpa_env_journal_l_{lang}.yml'
        assert loc.read_bytes().startswith(b'\xef\xbb\xbf')
        header, *lines = read(loc).splitlines()
        assert header == 'l_' + lang + ':'
        rows = dict(re.fullmatch(r' (\w+):\d* "([^"]+)"', line).groups() for line in lines)
        assert set(rows) == labels and len(rows) == len(lines), (lang, set(rows) ^ labels)
        assert not re.search(r'历年治理成效|建造力|construction capacity', read(loc), re.I)
        assert set(re.findall(r"ScriptValue\('(\w+)'\)", gui + read(loc))) == set(VALUES)
        status = rows[JE + '_status']
        assert 'ROOT.' not in status
        assert status.count('ScriptValue(') == 1
        assert f"[JournalEntry.GetCountry.MakeScope.ScriptValue('{PREFIX}total')|0]" in status
        assert not re.search(r'双重受灾|Both hazards|journal_both', status, re.I)
        for t in TRACKS:
            assert f'$building_ffpa_env_{t}_station$' in rows[PREFIX + 'order_' + t]
            for s in (*CATEGORIES, 'total', 'waiting'):
                key = f'{PREFIX}{t}_{s}'
                assert f"Country.MakeScope.ScriptValue('{key}')" in rows[key + '_count']
        assert '26' in rows[PREFIX + 'queue_ready'] and '30' in rows[PREFIX + 'order_desc']
    print(f'PASS: {len(roots)-1} mods, journal layouts {len(hosts)}, {len(labels)} bilingual keys, '
          'deduplicated total, 2 affected lists, 8 status lists, silent re-entry and public queue orders')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    check_scenarios()
    check_transfer_timing()
    check_interface(economy_roots(arguments(check_loaded=True)))
