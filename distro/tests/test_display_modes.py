"""One screen mode from the boot splash to the desktop (1.23): the logon screen and the desktop remember each screen's
best refresh rate (mwx7-refresh), and the boot menu hands it to the kernel (mwx7-display-boot). On the real PC's AOC
every mode change meant seconds of black: 60 Hz at logon, then 144 Hz after it.

    python3 distro/tests/test_display_modes.py
"""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'desktop', 'overlay', 'usr', 'share', 'mwx7', 'bin')


def load_refresh():
    loader = importlib.machinery.SourceFileLoader('mwx7_refresh', os.path.join(BIN, 'mwx7-refresh'))
    spec = importlib.util.spec_from_loader('mwx7_refresh', loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


R = load_refresh()


def screen(name, cur_hz, rates=(60.0, 119.982, 143.981), w=1920, h=1080):
    modes = [{'width': w, 'height': h, 'refresh': r, 'current': abs(r - cur_hz) < 0.01} for r in rates]
    modes.append({'width': 1280, 'height': 720, 'refresh': 165.0, 'current': False})  # other size: never picked
    return {'name': name, 'enabled': True, 'modes': modes}


class Fake:
    """wlr-randr: --json lists the screens, --mode switches one (recorded)."""

    def __init__(self, screens):
        self.screens, self.switched = screens, []

    def __call__(self, argv, **kw):
        if '--json' in argv:
            return subprocess.CompletedProcess(argv, 0, json.dumps(self.screens), '')
        self.switched.append((argv[2], argv[4]))
        return subprocess.CompletedProcess(argv, 0, '', '')


class Refresh(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, 'mwx7'))
        self.ini = os.path.join(self.d, 'mwx7', 'wayfire.ini')
        self.auto = os.path.join(self.d, 'mwx7', 'auto-modes')
        self.env = mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': self.d})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.d)

    def run_session(self, screens, ini='[core]\nplugins = a\n', nouveau=False):
        if ini is not None:
            open(self.ini, 'w').write(ini)
        fake = Fake(screens)
        with mock.patch.object(R.subprocess, 'run', fake), mock.patch.object(R, 'nouveau', lambda: nouveau):
            R.main(False)
        return fake

    def test_first_login_switches_and_remembers(self):
        fake = self.run_session([screen('DP-1', 60.0)])
        self.assertEqual(fake.switched, [('DP-1', '1920x1080@143.981Hz')])
        self.assertIn('[output:DP-1]\nmode = 1920x1080@143981', open(self.ini).read())
        self.assertEqual(open(self.auto).read(), 'DP-1 1920x1080@143981\n')

    def test_next_login_starts_in_it_nothing_switches(self):
        self.run_session([screen('DP-1', 60.0)])
        before = open(self.ini).read()
        fake = self.run_session([screen('DP-1', 143.981)], ini=None)
        self.assertEqual(fake.switched, [])
        self.assertEqual(open(self.ini).read(), before)

    def test_settings_choice_is_never_overridden(self):
        fake = self.run_session([screen('DP-1', 60.0)], ini='[output:DP-1]\nmode = 1920x1080@60000\nscale = 1\n')
        self.assertEqual(fake.switched, [])
        self.assertIn('mode = 1920x1080@60000', open(self.ini).read())
        self.assertFalse(os.path.exists(self.auto))

    def test_settings_choice_after_an_automatic_one(self):
        self.run_session([screen('DP-1', 60.0)])
        text = open(self.ini).read().replace('mode = 1920x1080@143981', 'mode = 1920x1080@119982')  # Settings
        fake = self.run_session([screen('DP-1', 119.982)], ini=text)
        self.assertEqual(fake.switched, [])
        self.assertIn('mode = 1920x1080@119982', open(self.ini).read())

    def test_automatic_mode_follows_another_monitor(self):
        self.run_session([screen('DP-1', 60.0)])
        fake = self.run_session([screen('DP-1', 60.0, rates=(60.0, 74.973))], ini=None)
        self.assertEqual(fake.switched, [('DP-1', '1920x1080@74.973Hz')])
        self.assertIn('mode = 1920x1080@74973', open(self.ini).read())

    def test_nouveau_stays_at_60(self):
        fake = self.run_session([screen('DP-1', 143.981)], nouveau=True)
        self.assertEqual(fake.switched, [('DP-1', '1920x1080@60.000Hz')])
        self.assertIn('mode = 1920x1080@60000', open(self.ini).read())

    def test_other_sections_untouched(self):
        ini = '[core]\nplugins = a\n\n[output:DP-1]\nscale = 1.25\n\n[input]\nxkb_layout = ro\n'
        self.run_session([screen('DP-1', 60.0)], ini=ini)
        text = open(self.ini).read()
        self.assertIn('[output:DP-1]\nmode = 1920x1080@143981\nscale = 1.25', text)
        self.assertIn('[input]\nxkb_layout = ro', text)

    def test_greeter_remembers_for_next_boot(self):
        modes = os.path.join(self.d, 'modes')
        fake = Fake([screen('DP-1', 60.0), screen('HDMI-A-1', 60.0, rates=(60.0,))])
        with mock.patch.object(R.subprocess, 'run', fake), mock.patch.object(R, 'nouveau', lambda: False), \
                mock.patch.object(R, 'MODES', modes):
            R.main(True)
        self.assertEqual(fake.switched, [('DP-1', '1920x1080@143.981Hz')])
        self.assertEqual(open(modes).read(), 'DP-1 1920x1080@143981\nHDMI-A-1 1920x1080@60000\n')


@unittest.skipUnless(shutil.which('grub-editenv'), 'needs grub-editenv (grub-common)')
class DisplayBoot(unittest.TestCase):
    def run_boot(self, modes_text):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        env, modes = os.path.join(d, 'mwx7.env'), os.path.join(d, 'modes')
        subprocess.run(['grub-editenv', env, 'create'], check=True)
        subprocess.run(['grub-editenv', env, 'set', 'mwx7_next=mwx7'], check=True)
        if modes_text is not None:
            open(modes, 'w').write(modes_text)
        e = dict(os.environ, MWX7_ENV=env, MWX7_MODES=modes)
        subprocess.run(['sh', os.path.join(BIN, 'mwx7-display-boot')], check=True, env=e)
        out = subprocess.run(['grub-editenv', env, 'list'], capture_output=True, text=True).stdout
        return dict(l.split('=', 1) for l in out.splitlines())

    def test_first_screen_goes_to_the_kernel(self):
        got = self.run_boot('DP-1 1920x1080@143981\nHDMI-A-1 1920x1080@60000\n')
        self.assertEqual(got.get('mwx7_video'), 'video=DP-1:1920x1080@144')
        self.assertEqual(got.get('mwx7_next'), 'mwx7')  # the boot menu's own values stay

    def test_rounding(self):
        self.assertEqual(self.run_boot('eDP-1 2560x1600@165003\n').get('mwx7_video'), 'video=eDP-1:2560x1600@165')
        self.assertEqual(self.run_boot('DP-2 1920x1080@59940\n').get('mwx7_video'), 'video=DP-2:1920x1080@60')

    def test_malformed_or_missing_sets_nothing(self):
        for text in (None, '', 'DP-1;reboot 1920x1080@60000\n', 'DP-1 1920x1080@60\n', 'DP-1 big\n'):
            self.assertNotIn('mwx7_video', self.run_boot(text), text)


if __name__ == '__main__':
    sys.exit(unittest.main())
