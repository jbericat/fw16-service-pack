# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run without sudo using python3 -B -m unittest discover -s tests."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from installer import menu, system


class SelectionTests(unittest.TestCase):
    def preview(self, *args, success=True):
        result = subprocess.run(['bash', 'install.sh', *args], text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout

    def test_presets(self):
        help_text = self.preview('--help')
        self.assertIn('Framework 16 Linux Service Pack', help_text)
        self.assertNotIn('[sudo]', help_text)
        self.assertIn('Requires sudo:', self.preview('numlock'))
        power = self.preview('fw16-power-mgmt')
        for feature in ('profiles', 'boot-brightness', 'sleep', 'display-recovery',
                        'hibernate-wifi', 'diagnostics', 'idle-dim', 'vitals'):
            self.assertIn(feature, power)
        desktop = self.preview('fw16-macos-desktop')
        self.assertNotIn('vitals', desktop)
        for feature in ('global-menu', 'multimonitor-bar', 'theme'):
            self.assertIn(feature, desktop)
        self.assertIn('WhiteSur theme and icons', help_text)
        self.assertNotIn('XWayland global menus', help_text)
        self.assertIn('Restore the configuration', self.preview('--uninstall', 'theme'))
        script = (Path(__file__).resolve().parents[1] / 'install.sh').read_text()
        start = script.index("if [[ -v 'selected[multimonitor-bar]' ]]; then")
        block = script[start:script.index('\nfi\n', start)]
        self.assertIn('force-workspaces-on-all-displays false', block)
        self.assertIn('workspaces-only-on-primary true', block)
        all_features = self.preview('--all')
        self.assertEqual(all_features.count('vitals'), 1)
        self.assertIn('driver-snapshot', all_features)
        self.assertIn('numlock', all_features)
        hardware = self.preview('hardware-firmware')
        lights = ('idle-lighting', 'boot-lighting', 'shutdown-lighting')
        self.assertEqual(self.preview('kb-backlight'), self.preview(*lights))
        for light in lights:
            self.assertIn(light, hardware)
            self.assertIn(light, all_features)
            self.assertNotIn(light, self.preview('drivers-patches'))
        self.assertNotIn('(kb-backlight)', help_text)
        self.assertIn('Hardware and Firmware', help_text)
        self.assertIn('LUKS Num Keypad', help_text)
        self.assertIn('numlock', hardware)
        self.assertIn('fingerprint-auth', hardware)
        self.assertIn('driver-snapshot', hardware)
        self.assertNotIn('numlock', self.preview('drivers-patches'))
        self.assertEqual(self.preview('luks-numlock'), self.preview('numlock'))
        for choice in ('panel-replay', 'touchpad-recovery'):
            self.assertIn(choice, hardware)
            self.assertNotIn(choice, all_features)
            self.assertIn(choice, self.preview('drivers-patches'))
            self.assertIn(choice, self.preview(choice, '--all'))
        self.assertNotIn('fingerprint-auth', all_features)
        self.assertNotIn('fingerprint-auth', self.preview('drivers-patches'))
        self.assertIn('fingerprint-auth', self.preview('fingerprint-auth', '--all'))
        self.assertIn('Restore the configuration', self.preview('--uninstall', 'fingerprint-auth'))

    def test_restore_validation(self):
        self.assertIn('Restore', self.preview('--uninstall', 'sleep'))
        self.preview('--uninstall', 'diagnostics', success=False)
        self.preview('--apply', '--check', 'sleep', success=False)
        self.preview('unknown', success=False)

    def test_picker(self):
        groups = [('Power', ['profiles', 'vitals']), ('Desktop', ['dock']),
                  ('Drivers', ['driver-snapshot', 'panel-replay'])]
        labels = {key: key for _, keys in groups for key in keys}

        def pick(keys):
            with patch.object(menu, 'curses') as curses, patch.object(menu, 'draw', return_value=(0, 0, 12, [])):
                curses.COLORS = 256
                curses.COLOR_PAIRS = 256
                screen = curses.initscr()
                screen.getmaxyx.return_value = (24, 90)
                screen.getch.side_effect = keys
                return menu.picker(screen, groups, labels, {'panel-replay'})

        self.assertEqual(pick(map(ord, ' nni')), ['profiles', 'vitals'])
        self.assertEqual(pick(map(ord, '  anni')), ['profiles', 'vitals', 'dock', 'driver-snapshot'])
        self.assertEqual(pick(map(ord, 'n ni')), ['profiles'])
        self.assertEqual(pick(map(ord, 'anq')), [])


class SystemTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        files = {f: {root / path.relative_to('/'): source for path, source in sources.items()}
                 for f, sources in system.FILES.items()}
        self.commands = []
        self.enterContext(patch.multiple(system, FILES=files, STATE=root / 'state',
                                         UNITS=root / 'etc/systemd/system', SBIN=root / 'usr/local/sbin',
                                         HOOKS=root / 'usr/lib/systemd/system-sleep',
                                         GRUB_DROPIN=root / system.GRUB_DROPIN.relative_to('/'),
                                         GRUB_CONFIG=root / 'grub.cfg'))
        self.enterContext(patch.object(system, 'run', side_effect=lambda *args: self.commands.append(args)))
        self.enterContext(patch.object(system.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)))
        self.enterContext(patch.object(system, 'backlight', return_value='amdgpu_bl1'))
        self.rebuild_real = system.rebuild_boot_image
        self.rebuild = self.enterContext(patch.object(system, 'rebuild_boot_image'))
        self.enterContext(patch.object(system.os, 'fchown'))
        file_state = system.file_state

        def state(path):
            result = file_state(path)
            if result:
                result.update(uid=0, gid=0)
            return result
        self.enterContext(patch.object(system, 'file_state', side_effect=state))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.records = system.STATE / 'originals.json'
        self.config = next(iter(files['sleep']))
        self.config.parent.mkdir(parents=True)
        self.config.write_text('prior settings')
        self.config.chmod(0o640)

    def test_upgrade_and_uninstall(self):
        system.GRUB_CONFIG.write_text('linux /vmlinuz root=x amdgpu.dcdebugmask=0x410')
        system.install(system.FILES, 1234, False)
        for feature, paths in system.FILES.items():
            for path in paths:
                self.assertEqual(system.file_state(path), system.desired(feature, 1234)['files'][str(path)])
                self.assertNotIn('@BACKLIGHT@', path.read_text())
                self.assertNotIn('@DESKTOP_UID@', path.read_text())
        self.assertIn('USER_ID=1234', (system.SBIN / 'fw16-power-profile-auto').read_text())
        self.assertIn(('systemctl', 'enable', 'fw16-touchpad-recover.service'), self.commands)
        self.assertNotIn(('systemctl', 'restart', 'fw16-touchpad-recover.service'), self.commands)
        self.rebuild.assert_called_once_with(True)
        self.config.write_text('local edit')
        system.install(['sleep'], 1234, False)
        system.install(system.FILES, 1234, True)
        self.assertEqual(self.config.read_text(), 'prior settings')
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o640)
        self.assertFalse(system.GRUB_DROPIN.exists())
        self.assertEqual(json.loads(self.records.read_text()), {})

    def test_failed_grub_verification_rolls_back_whole_batch(self):
        system.GRUB_CONFIG.write_text('linux /vmlinuz root=x')
        with self.assertRaisesRegex(ValueError, 'Missing AMD'):
            system.install(['sleep', 'panel-replay'], 1234, False)
        self.assertEqual(self.config.read_text(), 'prior settings')
        self.assertFalse(system.GRUB_DROPIN.exists())
        self.assertEqual(self.commands.count(('/usr/sbin/update-grub',)), 2)
        self.assertFalse((system.STATE / 'pending.json').exists())

    def test_interrupted_batch_recovers_before_next_operation(self):
        system.STATE.mkdir()
        original = system.snapshot('sleep')
        system.save(system.STATE / 'pending.json', dict(before={'sleep': original}, originals={}))
        self.config.write_text('interrupted')
        system.install(['sleep'], 1234, True)
        self.assertEqual(self.config.read_text(), 'prior settings')
        self.assertFalse((system.STATE / 'pending.json').exists())

    def test_boot_image_validation(self):
        with patch.object(system.Path, 'glob', return_value=[Path('/boot/initrd.img-test')]), \
                patch.object(system.Path, 'is_dir', return_value=True), \
                patch.object(system, 'output', return_value='scripts/init-premount/fw16-numlock') as entries:
            with self.assertRaisesRegex(ValueError, 'setleds'):
                self.rebuild_real(True)
            entries.return_value += '\nusr/bin/setleds'
            self.rebuild_real(True)

    def test_symlink_refused(self):
        system.GRUB_DROPIN.parent.mkdir(parents=True)
        system.GRUB_DROPIN.symlink_to(self.config)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            system.install(['panel-replay'], 1234, False)
        self.assertEqual(self.config.read_text(), 'prior settings')


class BannerTests(unittest.TestCase):
    def test_sizes_and_fallback(self):
        for width, height, rows in [(150, 38, 12), (108, 30, 11), (80, 24, 6), (46, 10, 1)]:
            lines = menu.banner_for(width, height, 'utf-8')
            self.assertEqual(len(lines), rows)
            self.assertLessEqual(max(map(len, lines)), width - 2)
        self.assertEqual(menu.banner_for(150, 38, 'ascii'), menu.TITLE)

    def test_highlight_moves_up_and_left(self):
        class Frame:
            def __init__(self):
                self.bright = []

            def addstr(self, y, x, char, style):
                if style == 2:
                    self.bright.append((y, x))

        lines = menu.banner_for(150, 38, 'UTF-8')
        centers = []
        for phase in (.32, .68):
            frame = Frame()
            menu.paint_banner(frame, lines, [(0, 1, 2)], 1, 75, phase)
            centers.append([sum(values) / len(values) for values in zip(*frame.bright)])
        self.assertGreater(centers[0][0], centers[1][0])
        self.assertGreater(centers[0][1], centers[1][1])


class FooterTests(unittest.TestCase):
    def test_hints_do_not_intersect_click_targets(self):
        for width, height in [(46, 10), (78, 24), (80, 24), (82, 24), (112, 30), (150, 38)]:
            screen = unittest.mock.Mock(encoding='utf-8')
            screen.getmaxyx.return_value = (height, width)
            left, top, _, hits = menu.draw(
                screen, (0, 1, 2, 3), [('Tools', ['ghostty'])], {'ghostty': 'Ghostty'},
                set(), menu.FEATURES, 0, 0, 0, banner=menu.banner_for(width, height, 'utf-8'))
            rows = {}
            for call in screen.addnstr.call_args_list:
                y, x, text, *_ = call.args
                if any(key in text for key in ('(Space)', '(Tab)', '(A)', 'Jordi Bericat')):
                    rows[text.strip()] = y
                    for row, start, end, *_ in hits:
                        if row == y - top:
                            self.assertTrue(x + len(text) <= left + start or x >= left + end)
            self.assertEqual(len(rows), 4)
            expected = 'Jordi Bericat · GPLv3+' if width == 46 else 'By Jordi Bericat  ·  GPL-3.0-or-later'
            self.assertIn(expected, rows)

    def test_license_and_count_fit_small_ascii_terminal(self):
        screen = unittest.mock.Mock(encoding='ascii')
        screen.getmaxyx.return_value = (10, 46)
        menu.draw(screen, (0, 1, 2, 3), [('Tools', ['ghostty'])], {'ghostty': 'Ghostty'},
                  set(range(38)), menu.FEATURES, 0, 0, 0)
        positions = {c.args[2]: c.args[1] for c in screen.addnstr.call_args_list}
        credit = 'Jordi Bericat | GPLv3+'
        self.assertLess(positions[credit] + len(credit), positions['38 selected'])

    def test_input_map_labels(self):
        help_text = subprocess.check_output(['bash', 'install.sh', '--help'], text=True)
        self.assertIn('Jordi Bericat | GPL-3.0-or-later', help_text)
        self.assertIn('Ghostty keybindings', help_text)
        self.assertIn('GNOME keybindings', help_text)
        self.assertNotIn('readline', help_text)
