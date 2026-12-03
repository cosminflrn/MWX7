"""Searchable dropdowns (time zone, keyboard, fonts, apps) find what is typed anywhere in an entry: "buch" finds
Europe/Bucharest. GTK's default only matches the start of the entry, so "buch" found nothing (Settings, Dec 2026).

    python3 distro/tests/test_dropdown_search.py
"""
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'desktop', 'overlay', 'usr', 'share', 'mwx7')
FILES = [os.path.join(ROOT, 'settings', 'settings.py'), os.path.join(ROOT, 'oobe', 'oobe.py')]


class EveryDropdown(unittest.TestCase):
    def test_every_searchable_dropdown_matches_anywhere(self):
        found = 0
        for path in FILES:
            src = open(path).read()
            for m in re.finditer(r'^( *)(\w+)\.set_enable_search\(True\)\n(.*)\n', src, re.M):
                found += 1
                self.assertIn('%s.set_search_match_mode(Gtk.StringFilterMatchMode.SUBSTRING)' % m[2], m[3],
                              '%s: %s searches by the start of the entry only' % (os.path.basename(path), m[2]))
        self.assertGreaterEqual(found, 6)


class RealGtk(unittest.TestCase):
    def test_buch_finds_bucharest(self):
        try:
            import gi
            gi.require_version('Gtk', '4.0')
            from gi.repository import Gtk
        except (ImportError, ValueError):
            self.skipTest('GTK 4 is not installed here')
        if not hasattr(Gtk.StringFilterMatchMode, 'SUBSTRING'):
            self.skipTest('GTK older than 4.12')
        zones = Gtk.StringList.new(['Europe/Budapest', 'Europe/Bucharest', 'Europe/Busingen', 'America/New_York'])
        f = Gtk.StringFilter.new(Gtk.PropertyExpression.new(Gtk.StringObject, None, 'string'))
        f.set_match_mode(Gtk.StringFilterMatchMode.SUBSTRING)
        f.set_search('buch')
        shown = [o.get_string() for o in Gtk.FilterListModel.new(zones, f)]
        self.assertEqual(shown, ['Europe/Bucharest'])
        f.set_search('new y')
        self.assertEqual([o.get_string() for o in Gtk.FilterListModel.new(zones, f)], [])  # time zone ids use "_"
        f.set_search('york')
        self.assertEqual([o.get_string() for o in Gtk.FilterListModel.new(zones, f)], ['America/New_York'])


if __name__ == '__main__':
    sys.exit(unittest.main())
