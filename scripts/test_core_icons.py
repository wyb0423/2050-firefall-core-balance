"""Exercise failure cases against temporary providers without touching the playset."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import core_icons as art
from pdx_script import ROOT, mapping, parse


class IconTests(unittest.TestCase):
    def setUp(self):
        self.laws = mapping(parse(ROOT / 'common/laws/ffpa_postwar_laws.txt'))
        self.key = 'law_ffpa_emergency_rationing'
        self.law = mapping(self.laws[self.key])
        self.path = Path(art.ICONS[self.key][0])
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.other = Path(temp.name)

    def test_bindings(self):
        expected = set(art.ICONS)
        for source in ('laws/ffpa_postwar_laws', 'state_traits/ffpa_env_traits',
                       'buildings/ffpa_env_stations', 'production_methods/ffpa_env_stations',
                       'journal_entries/ffpa_env_journal'):
            for key, block in mapping(parse(ROOT / 'common' / (source + '.txt'))).items():
                expected.remove(key)
                art.check_icon([ROOT], key, mapping(block))
        self.assertFalse(expected)

    def test_missing(self):
        with self.assertRaisesRegex(AssertionError, 'provider'):
            art.check_icon([self.other], self.key, self.law)

    def test_vanilla_fallback(self):
        self.law['icon'] = '"gfx/interface/icons/law_icons/interventionism.dds"'
        with self.assertRaisesRegex(AssertionError, self.key):
            art.check_icon([ROOT], self.key, self.law)

    def test_duplicate_binding(self):
        self.law['icon'] = mapping(self.laws['law_ffpa_provisional_council'])['icon']
        with self.assertRaisesRegex(AssertionError, self.key):
            art.check_icon([ROOT], self.key, self.law)

    def test_later_override(self):
        target = self.other / self.path
        target.parent.mkdir(parents=True)
        target.write_bytes((ROOT / self.path).read_bytes())
        with self.assertRaisesRegex(AssertionError, 'provider'):
            art.check_icon([ROOT, self.other], self.key, self.law)

    def test_mips_and_payload(self):
        data = (ROOT / self.path).read_bytes()
        target = self.other / self.path
        target.parent.mkdir(parents=True)
        with patch.object(art, 'ROOT', self.other):
            for blob in (data[:-4], data[:84] + b'DXT5' + data[88:],
                         data[:-1] + bytes([data[-1] ^ 1])):
                target.write_bytes(blob)
                with self.assertRaisesRegex(AssertionError, self.key):
                    art.check_icon([self.other], self.key, self.law)
