"""Settings -> Updates -> Device firmware: the message comes from fwupdmgr's own error line, never from its progress
lines ("Downloading…: 36%"), which made every failure read "Is the PC online?" with "Updating lvfs" as the only
detail (real PC, Dec 2026). The outputs in data/ are Debian 13's fwupd 2.0.20 (stderr, then stdout, as mwx7-admin
relays them): a refresh that worked, and one without network.

    python3 distro/tests/test_fwupd_messages.py
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, '..', 'desktop', 'overlay', 'usr', 'share', 'mwx7', 'settings', 'settings.py')).read()
# The helper alone (settings.py needs GTK to import): its source, run as a plain function.
m = re.search(r'    def fwupd_error_text\(out\):\n(.*?)\n\n    def ', SRC, re.S)
ns = {'re': re}
exec('def fwupd_error_text(out):\n' + m.group(1), ns)
error_text = ns['fwupd_error_text']
k = re.search(r"if any\(w in low for w in (\(.*?\))\):", SRC, re.S)
OFFLINE_WORDS = eval(k.group(1))


def data(name):
    return open(os.path.join(HERE, 'data', name)).read()


class Messages(unittest.TestCase):
    def test_offline_says_so_and_shows_why(self):
        line = error_text(data('fwupd-refresh-offline.txt'))
        self.assertEqual(line, 'Failed to download metadata for lvfs: network is unreachable: Network unreachable')
        self.assertTrue(any(w in line.lower() for w in OFFLINE_WORDS))

    def test_progress_and_normal_lines_are_not_the_error(self):
        line = error_text(data('fwupd-refresh-ok.txt'))
        self.assertNotIn('%', line)
        self.assertNotEqual(line, 'Updating lvfs')
        self.assertFalse(any(w in line.lower() for w in OFFLINE_WORDS))

    def test_other_failures_are_not_called_offline(self):
        for line in ('Failed to download metadata for lvfs: SSL certificate problem: certificate has expired',
                     'Failed to download metadata for lvfs: HTTP error 429: Too Many Requests',
                     'Failed to verify metadata signature'):
            got = error_text('Downloading…: 40%\nUpdating lvfs\n' + line + '\n')
            self.assertEqual(got, line)
            self.assertFalse(any(w in got.lower() for w in OFFLINE_WORDS), line)

    def test_dns_failure_is_offline(self):
        got = error_text("Idle…: 0%\nFailed to download metadata for lvfs: Could not resolve host: cdn.fwupd.org\nUpdating lvfs\n")
        self.assertTrue(any(w in got.lower() for w in OFFLINE_WORDS))


if __name__ == '__main__':
    sys.exit(unittest.main())
