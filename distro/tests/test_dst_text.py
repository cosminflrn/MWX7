"""Settings -> Date & time: summer/winter time changes by itself with the time zone; the page says when the next change
is (asked for on the real PC, Dec 2026, like Windows' "Adjust for daylight saving time automatically").

    python3 distro/tests/test_dst_text.py
"""
import os
import re
import sys
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, '..', 'desktop', 'overlay', 'usr', 'share', 'mwx7', 'settings', 'settings.py')).read()
m = re.search(r'    def dst_text\(zone, start=None\):\n(.*?)\n\n    (?:#|def |@)', SRC, re.S)
ns = {}
exec('def dst_text(zone, start=None):\n' + m.group(1), ns)
dst_text = ns['dst_text']


class Dst(unittest.TestCase):
    def test_bucharest_in_winter(self):
        got = dst_text('Europe/Bucharest', datetime(2026, 12, 4, 7, 41, tzinfo=timezone.utc))
        self.assertEqual(got, 'Summer and winter time change by themselves. Next: 28 March 2027, '
                              'the clock goes forward one hour.')

    def test_bucharest_in_summer(self):
        got = dst_text('Europe/Bucharest', datetime(2027, 6, 1, tzinfo=timezone.utc))
        self.assertIn('31 October 2027, the clock goes back one hour', got)

    def test_no_summer_time(self):
        self.assertEqual(dst_text('Asia/Tokyo', datetime(2026, 12, 4, tzinfo=timezone.utc)), 'This time zone has no summer time.')

    def test_unknown_zone(self):
        self.assertEqual(dst_text('Not/AZone'), '')


if __name__ == '__main__':
    sys.exit(unittest.main())
