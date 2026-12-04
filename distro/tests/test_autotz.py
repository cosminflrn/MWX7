"""Settings -> Date & time -> "Set the time zone automatically" (asked for on the real PC, Dec 2026): mwx7-autotz asks
lookup services in turn and only takes a time zone this PC knows.

    python3 distro/tests/test_autotz.py          (ONLINE=1 also asks the real services once)
"""
import importlib.machinery
import importlib.util
import os
import sys
import unittest
import unittest.mock

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'desktop', 'overlay', 'usr', 'share', 'mwx7', 'bin')
loader = importlib.machinery.SourceFileLoader('autotz', os.path.join(BIN, 'mwx7-autotz'))
A = importlib.util.module_from_spec(importlib.util.spec_from_loader('autotz', loader))
loader.exec_module(A)
KNOWN = {'Europe/Bucharest', 'Europe/Berlin', 'America/New_York'}


def answers(**by_host):
    def fetch(url):
        for host, value in by_host.items():
            if host in url:
                if isinstance(value, Exception):
                    raise value
                return value
        raise OSError('offline')
    return fetch


class Default(unittest.TestCase):
    def test_on_unless_switched_off(self):
        import tempfile
        d = tempfile.mkdtemp()
        with unittest.mock.patch.object(A, 'OFF', os.path.join(d, 'auto-timezone-off')):
            self.assertTrue(A.enabled())  # a new account, or one that never touched the switch
            open(A.OFF, 'w').close()
            self.assertFalse(A.enabled())


class Detect(unittest.TestCase):
    def test_first_service(self):
        f = answers(ipinfo={'timezone': 'Europe/Bucharest'}, ipwho={'timezone': {'id': 'Europe/Berlin'}})
        self.assertEqual(A.detect(f, KNOWN), 'Europe/Bucharest')

    def test_falls_back_when_one_fails_or_says_nothing(self):
        self.assertEqual(A.detect(answers(ipinfo=OSError('429'), ipwho={'timezone': {'id': 'Europe/Berlin'}}), KNOWN),
                         'Europe/Berlin')
        self.assertEqual(A.detect(answers(ipinfo={}, ipwho={'success': False}, ipapi={'timezone': 'America/New_York'}),
                                  KNOWN), 'America/New_York')

    def test_unknown_or_odd_zones_are_not_taken(self):
        f = answers(ipinfo={'timezone': 'Mars/Olympus'}, ipwho={'timezone': '../../etc/passwd'}, ipapi={'timezone': 5})
        self.assertIsNone(A.detect(f, KNOWN))

    def test_offline(self):
        self.assertIsNone(A.detect(answers(), KNOWN))

    @unittest.skipUnless(os.environ.get('ONLINE'), 'ONLINE=1 to ask the real services')
    def test_real_services(self):
        import zoneinfo
        zone = A.detect(known=zoneinfo.available_timezones())
        self.assertIn('/', zone or '')
        print('found', zone)


if __name__ == '__main__':
    sys.exit(unittest.main())
