# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Simulate first boot and missing devices without changing the test host."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from installer import packages, prepare, system, xremap


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_only_selected_dependencies(self):
        with patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False):
            self.assertEqual(packages.missing_packages({'vscode'}), ['ansible-core'])
            self.assertEqual(packages.missing_packages({'copyq', 'copyq-settings', 'ghostty', 'ghostty-style'}),
                             ['ansible-core', 'copyq', 'dconf-cli', 'fontconfig', 'ghostty',
                              'libglib2.0-bin', 'procps', 'python3-pygments', 'ydotool'])
            self.assertEqual(packages.missing_packages({'mousepad-settings'}),
                             ['libglib2.0-bin', 'mousepad', 'xdg-utils'])
            self.assertEqual(packages.missing_packages({'thunar'}),
                             ['ansible-core', 'dconf-cli', 'libglib2.0-bin', 'thunar', 'xdg-utils', 'xfconf'])
            self.assertEqual(packages.missing_packages({'global-menu'}),
                             ['appmenu-gtk3-module', 'dconf-cli', 'gir1.2-gtk-3.0',
                              'libglib2.0-bin', 'make', 'python3-dbus', 'python3-gi',
                              'python3-setuptools'])
            self.assertEqual(packages.missing_packages({'theme'}),
                             ['dconf-cli', 'gnome-shell-extension-user-theme',
                              'gtk-update-icon-cache', 'libglib2.0-bin',
                              'libglib2.0-dev-bin', 'libxml2-utils', 'sassc'])
            self.assertEqual(packages.missing_packages({'fingerprint-auth'}),
                             ['fprintd', 'libfprint-2-2', 'libfprint-2-tod1', 'libpam-fprintd'])
            self.assertEqual(packages.missing_packages({'bitwarden-desktop'}), ['libsecret-1-0'])
            self.assertEqual(packages.missing_packages({'sleep'}), [])

    def test_vitals_requires_gtop_typelib(self):
        with patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False):
            self.assertIn('gir1.2-gtop-2.0', packages.missing_packages({'vitals'}))

    def test_apt_refuses_to_install_after_failed_simulation(self):
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)) as run:
            with self.assertRaisesRegex(ValueError, 'simulation failed'):
                packages.apt(['htop'], True)
            self.assertEqual(run.call_count, 1)
            self.assertIn('--no-remove', run.call_args.args[0])

    def test_apt_can_skip_recommends(self):
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)) as run:
            packages.apt(['local.deb'], True, recommends=False)
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertIn('--no-install-recommends', call.args[0])

    def test_terminal_font_extracts_complete_family(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / 'RobotoMono.zip'
            with zipfile.ZipFile(archive_path, 'w') as archive:
                for name in ('RobotoMonoNerdFont-Regular.ttf', 'RobotoMonoNerdFontMono-Regular.ttf',
                             'RobotoMonoNerdFontMono-BoldItalic.ttf', 'RobotoMonoNerdFontPropo-Regular.ttf',
                             'LICENSE.txt', 'README.md', '../escape.ttf'):
                    archive.writestr(name, name)
            data = Path(tmp) / 'data'
            with patch.dict(os.environ, {'XDG_DATA_HOME': str(data)}), \
                    patch.object(packages.shutil, 'which', return_value='/usr/bin/fc-match'), \
                    patch.object(packages.subprocess, 'check_output', return_value='Ubuntu Sans Mono'), \
                    patch.object(packages, 'download', return_value=archive_path), \
                    patch.object(packages.subprocess, 'run') as run:
                packages.terminal_font(True)
            dest = data / 'fonts/fw16-roboto-mono'
            self.assertEqual(sorted(path.name for path in dest.iterdir()),
                             ['LICENSE.txt', 'RobotoMonoNerdFont-Regular.ttf',
                              'RobotoMonoNerdFontMono-BoldItalic.ttf', 'RobotoMonoNerdFontMono-Regular.ttf',
                              'RobotoMonoNerdFontPropo-Regular.ttf'])
            run.assert_called_once_with(['fc-cache', str(dest)], check=True)

    def test_bad_download_never_installed(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(packages.platform, 'machine', return_value='x86_64'), \
                patch.object(packages.urllib.request, 'urlopen', return_value=io.BytesIO(b'invalid')), \
                patch.object(subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                packages.binary('xremap', Path(tmp) / 'xremap', True)
            run.assert_not_called()


    def test_vendor_staging_preserves_private_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / 'fw16-service-pack/packages/insync.deb'
            local.parent.mkdir(parents=True)
            local.write_bytes(b'local package')
            local.chmod(0o600)

            def inspect(paths, apply):
                staged = Path(paths[0])
                self.assertEqual(staged.read_bytes(), local.read_bytes())
                self.assertEqual(staged.parent.stat().st_mode & 0o777, 0o711)
                self.assertEqual(staged.stat().st_mode & 0o777, 0o644)
                self.assertEqual(staged.parent.parent, Path('/tmp'))

            with patch.dict(os.environ, {'XDG_DATA_HOME': tmp}), \
                    patch.object(packages.shutil, 'which', return_value=None), \
                    patch.object(packages, 'installed', return_value=False), \
                    patch.object(subprocess, 'check_output', return_value='insync'), \
                    patch.object(packages, 'apt', side_effect=inspect) as apt:
                packages.vendor_deb('insync', True)
                apt.assert_called_once()
            self.assertEqual(local.stat().st_mode & 0o777, 0o600)


class ShellVersionTests(unittest.TestCase):
    def test_shell_version_parsing(self):
        with patch.object(prepare.subprocess, 'check_output', return_value='GNOME Shell 50.1\n'):
            self.assertEqual(prepare.shell_version(), (50, 1))
        with patch.object(prepare.subprocess, 'check_output', side_effect=OSError):
            self.assertIsNone(prepare.shell_version())


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(packages, 'missing_packages', return_value=[]))
        self.snap_needed = self.enterContext(patch.object(packages, 'snap_needed', return_value=False))
        self.shell = self.enterContext(patch.object(prepare, 'shell_version', return_value=(50, 1)))
        self.apt = self.enterContext(patch.object(packages, 'apt'))
        self.backup = self.enterContext(patch.object(prepare, 'backup_desktop'))
        self.check = self.enterContext(patch.object(system, 'check_feature'))

    def test_qemu_even_when_smbios_spoofs_framework(self):
        guest = subprocess.CompletedProcess([], 0, stdout='kvm\n')
        with patch.object(subprocess, 'run', return_value=guest), patch.object(Path, 'read_text') as read:
            self.assertFalse(prepare.physical_framework())
            read.assert_not_called()
            ready, skipped, failed = prepare.prepare(prepare.PHYSICAL | {'vscode', 'mouse'}, True)
        self.assertEqual(ready, {'vscode', 'mouse'})
        self.assertEqual(set(skipped), prepare.PHYSICAL)
        self.assertFalse(failed)
        self.check.assert_not_called()

    def test_old_gnome_fails_extension_features(self):
        with patch.object(prepare, 'shell_version', return_value=(49, 0)):
            ready, skipped, failed = prepare.prepare({'arcmenu', 'vitals', 'vscode', 'mouse'}, True)
        self.assertEqual(ready, {'vscode', 'mouse'})
        self.assertEqual(set(failed), {'arcmenu', 'vitals'})
        self.assertIn('Requires GNOME Shell 50', failed['arcmenu'])
        self.assertFalse(skipped)

    def test_unknown_gnome_version_fails_extension_features(self):
        with patch.object(prepare, 'shell_version', return_value=None):
            ready, _, failed = prepare.prepare({'vitals'}, False)
        self.assertEqual(ready, set())
        self.assertIn('Could not determine the GNOME Shell version', failed['vitals'])

    def test_no_hibernation_does_not_block_other_features(self):
        def probe(name):
            if name == 'sleep':
                raise ValueError('Missing resume swap')
        self.check.side_effect = probe
        with patch.object(prepare, 'physical_framework', return_value=True):
            ready, skipped, failed = prepare.prepare({'sleep', 'profiles', 'vscode'}, True)
        self.assertEqual(ready, {'profiles', 'vscode'})
        self.assertEqual(skipped, {'sleep': 'Missing resume swap'})
        self.assertFalse(failed)

    def test_vscode_installs_snap_when_missing(self):
        with patch.object(packages, 'snap_needed', side_effect=lambda feature: feature == 'vscode'), \
                patch.object(packages, 'snap_install') as snap:
            ready, skipped, failed = prepare.prepare({'vscode', 'mouse'}, True)
        self.assertEqual(ready, {'vscode', 'mouse'})
        self.assertFalse(skipped)
        self.assertFalse(failed)
        snap.assert_called_once_with('vscode', True)

    def test_vscode_snap_failure_is_reported(self):
        with patch.object(packages, 'snap_needed', side_effect=lambda feature: feature == 'vscode'), \
                patch.object(packages, 'snap_install', side_effect=ValueError('snap failed')):
            ready, _, failed = prepare.prepare({'vscode', 'mouse'}, True)
        self.assertEqual(ready, {'mouse'})
        self.assertEqual(failed, {'vscode': 'snap failed'})

    def test_bitwarden_deb_runs_in_check_and_reports_failures(self):
        with patch.object(packages, 'bitwarden') as install:
            ready, skipped, failed = prepare.prepare({'bitwarden-desktop'}, False)
        self.assertEqual(ready, {'bitwarden-desktop'})
        self.assertFalse(skipped)
        self.assertFalse(failed)
        install.assert_called_once_with(False)
        with patch.object(packages, 'bitwarden', side_effect=ValueError('deb failed')):
            ready, skipped, failed = prepare.prepare({'bitwarden-desktop'}, True)
        self.assertEqual(ready, set())
        self.assertFalse(skipped)
        self.assertEqual(failed, {'bitwarden-desktop': 'deb failed'})

    def test_fingerprint_auth_is_physical_only_and_checked(self):
        with patch.object(prepare, 'physical_framework', return_value=True):
            ready, skipped, failed = prepare.prepare({'fingerprint-auth'}, True)
        self.assertEqual(ready, {'fingerprint-auth'})
        self.assertFalse(skipped)
        self.assertFalse(failed)
        self.check.assert_called_once_with('fingerprint-auth')
        with patch.object(prepare, 'physical_framework', return_value=False):
            ready, skipped, failed = prepare.prepare({'fingerprint-auth'}, True)
        self.assertEqual(ready, set())
        self.assertIn('fingerprint-auth', skipped)
        self.assertFalse(failed)

    def test_check_does_not_write_or_download(self):
        with patch.object(packages, 'installed', return_value=False), \
                patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages, 'bitwarden'), \
                patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'download') as download, \
                patch.object(subprocess, 'check_output', return_value=''), patch.object(subprocess, 'run') as run:
            features = {'arcmenu', 'workspaces', 'vitals', 'insync', 'openlogi', 'bitwarden-desktop'}
            self.assertEqual(prepare.prepare(features, False), (features, {}, {}))
            self.apt.assert_called_once_with([], False)
            download.assert_not_called()
            run.assert_not_called()
            self.backup.assert_not_called()

    def test_optional_failure_reported_separately(self):
        with patch.object(packages, 'vendor_deb', side_effect=ValueError('bad package')):
            ready, skipped, failed = prepare.prepare({'openlogi', 'vscode'}, True)
        self.assertEqual(ready, {'vscode'})
        self.assertEqual(failed, {'openlogi': 'bad package'})
        self.assertFalse(skipped)

    def test_declined_extension_does_not_overwrite_extension_list(self):
        existing = set(prepare.PRESET) - {prepare.ARCMENU}
        cancelled = subprocess.CompletedProcess([], 0, stdout="('cancelled',)", stderr='')
        with patch.object(prepare, 'extensions', return_value=existing), \
                patch.object(subprocess, 'run', return_value=cancelled) as run:
            ready, skipped, failed = prepare.prepare({'arcmenu', 'extensions', 'workspaces'}, True)
            run.assert_called_once()
            self.assertEqual(set(failed), {'arcmenu', 'extensions'})
            self.assertFalse(skipped)
            self.assertEqual(ready, {'workspaces'})
            self.backup.assert_called_once()

    def test_dbus_disconnect_waits_for_real_installation(self):
        disconnected = subprocess.CompletedProcess([], 1, stdout='', stderr='DBus.Error.NoReply')
        with patch.object(prepare, 'extensions', side_effect=[set(), set(), {prepare.ARCMENU}]), \
                patch.object(subprocess, 'run', return_value=disconnected) as run, \
                patch.object(prepare.time, 'sleep') as sleep:
            self.assertEqual(prepare.prepare({'arcmenu'}, True), ({'arcmenu'}, {}, {}))
            run.assert_called_once()
            sleep.assert_called_once()

    def test_extension_timeout_is_a_failure(self):
        with patch.object(prepare.sys.stdin, 'isatty', return_value=False), \
                patch.object(prepare, 'extensions', return_value=set()), \
                patch.object(prepare.time, 'monotonic', side_effect=[0, 100]), \
                patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'ok', '')):
            ready, skipped, failed = prepare.prepare({'vitals', 'mouse'}, True)
            self.assertEqual(ready, {'mouse'})
            self.assertFalse(skipped)
            self.assertIn('not installed', failed['vitals'])

    def test_late_approval_finishes_without_new_prompt(self):
        with patch.object(prepare.sys.stdin, 'isatty', return_value=True), \
                patch.object(prepare, 'extensions', side_effect=[set(), {'late'}]), \
                patch.object(prepare.select, 'select', return_value=([], [], [])):
            prepare.wait_for_extension('late', timeout=0)

    def test_no_overlapping_extension_dialogs_on_timeout(self):
        with patch.object(prepare, 'extensions', return_value=set()), \
                patch.object(prepare, 'install_extension', side_effect=prepare.PendingDialog('waiting')) as request:
            ready, _, failed = prepare.prepare({'arcmenu', 'vitals', 'mouse'}, True)
            request.assert_called_once()
            self.assertEqual(ready, {'mouse'})
            self.assertEqual(set(failed), {'arcmenu', 'vitals'})

    def test_xremap_extension_failure_never_changes_input_access(self):
        with patch.object(prepare, 'has_keyboard_access', return_value=True), \
                patch.object(packages, 'binary'), patch.object(prepare, 'extensions', return_value=set()), \
                patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'cancelled', '')), \
                patch.object(prepare, 'request_access') as grant:
            ready, _, failed = prepare.prepare({'xremap', 'mouse'}, True)
            self.assertEqual(ready, {'mouse'})
            self.assertIn('xremap', failed)
            grant.assert_not_called()

    def test_device_grants_never_implicit(self):
        for interactive in (False, True):
            with patch.dict(prepare.os.environ, {'SSH_CONNECTION': ''}), \
                    patch.object(prepare.sys.stdin, 'isatty', return_value=interactive), \
                    patch('builtins.input', return_value='') as prompt, \
                    patch.object(Path, 'exists', return_value=False), \
                    patch.object(subprocess, 'run') as run:
                self.assertFalse(prepare.request_access('xremap', 'read keystrokes', []))
                self.assertEqual(prompt.called, interactive)
                run.assert_not_called()

    def test_global_menu_and_multimonitor_extensions(self):
        self.assertEqual(prepare.EXTENSIONS['global-menu'], (prepare.GLOBAL_MENU,))
        self.assertEqual(prepare.EXTENSIONS['multimonitor-bar'], (prepare.MONITOR_BAR,))
        present = {prepare.GLOBAL_MENU, prepare.MONITOR_BAR}
        with patch.object(prepare, 'extensions', return_value=present), \
                patch.object(packages, 'global_menu') as daemon:
            ready, skipped, failed = prepare.prepare({'global-menu', 'multimonitor-bar'}, True)
        self.assertEqual(ready, {'global-menu', 'multimonitor-bar'})
        self.assertFalse(skipped)
        self.assertFalse(failed)
        daemon.assert_called_once_with(True)

    def test_global_menu_daemon_failure_is_reported(self):
        with patch.object(packages, 'global_menu', side_effect=ValueError('build failed')):
            ready, skipped, failed = prepare.prepare({'global-menu'}, True)
        self.assertEqual(ready, set())
        self.assertFalse(skipped)
        self.assertEqual(failed, {'global-menu': 'build failed'})

    def test_theme_requires_shell_50_and_install_reports_failures(self):
        with patch.object(prepare, 'shell_version', return_value=(49, 0)), \
                patch.object(prepare.theme, 'install') as install:
            ready, skipped, failed = prepare.prepare({'theme', 'vscode'}, True)
        self.assertEqual(ready, {'vscode'})
        self.assertFalse(skipped)
        self.assertIn('Requires GNOME Shell 50', failed['theme'])
        install.assert_not_called()
        with patch.object(prepare.theme, 'install') as install:
            ready, skipped, failed = prepare.prepare({'theme'}, True)
        self.assertEqual(ready, {'theme'})
        self.assertFalse(skipped)
        self.assertFalse(failed)
        install.assert_called_once_with(True)
        with patch.object(prepare.theme, 'install', side_effect=ValueError('build failed')):
            ready, skipped, failed = prepare.prepare({'theme'}, True)
        self.assertEqual(ready, set())
        self.assertFalse(skipped)
        self.assertEqual(failed, {'theme': 'build failed'})

    def test_no_access_on_unattended_apply_skips_only_xremap(self):
        with patch.object(prepare, 'has_keyboard_access', return_value=False), \
                patch.object(prepare, 'keyboard_devices', return_value=[Path('/'), Path('/dev/null')]), \
                patch.object(prepare.sys.stdin, 'isatty', return_value=False), \
                patch.object(packages, 'binary') as binary:
            ready, skipped, failed = prepare.prepare({'xremap', 'vscode'}, True)
            self.assertEqual(ready, {'vscode'})
            self.assertIn('not approved', skipped['xremap'])
            self.assertFalse(failed)
            binary.assert_not_called()

    def test_copyq_settings_skips_without_uinput_access(self):
        with patch.object(prepare.os, 'access', return_value=False), \
                patch.object(prepare.sys.stdin, 'isatty', return_value=False), \
                patch.object(prepare.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)), \
                patch.object(prepare.toolset, 'plan') as toolset_plan, \
                patch.object(prepare, 'request_access') as request:
            ready, skipped, failed = prepare.prepare({'copyq-settings', 'vscode'}, True)
        self.assertEqual(ready, {'vscode'})
        self.assertIn('not approved', skipped['copyq-settings'])
        self.assertFalse(failed)
        request.assert_not_called()
        toolset_plan.assert_not_called()

    def test_copyq_settings_prompts_separately_for_uinput(self):
        with patch.object(prepare.os, 'access', side_effect=[False, True]), \
                patch.object(prepare.sys.stdin, 'isatty', return_value=True), \
                patch.object(prepare.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)), \
                patch.object(prepare.toolset, 'plan') as toolset_plan, \
                patch.object(prepare, 'request_access', return_value=True) as request:
            ready, skipped, failed = prepare.prepare({'copyq-settings'}, True)
        self.assertEqual(ready, {'copyq-settings'})
        self.assertFalse(skipped)
        self.assertFalse(failed)
        request.assert_called_once()
        self.assertEqual(request.call_args.args[0], 'ydotool')
        self.assertEqual(request.call_args.args[2], [Path('/dev/uinput')])
        toolset_plan.assert_called_once()


class InputTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(prepare, 'wait_for_extension'))
        self.enterContext(patch.object(xremap, 'unit_state', return_value=False))
        self.enterContext(patch.object(subprocess, 'check_output', return_value=b'acl'))
        self.enterContext(patch.object(prepare, 'keyboard_devices', return_value=[Path('/dev/null'), Path('/')]))
        self.enterContext(patch.object(prepare.time, 'sleep'))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.run = self.enterContext(patch.object(subprocess, 'run'))

    def test_failed_install_rolls_back_new_grant(self):
        with tempfile.TemporaryDirectory() as tmp:
            rule = Path(tmp) / '71-fw16-xremap.rules'

            def grant(*_):
                rule.touch()
                return True

            with patch.object(xremap, 'RULE', rule), patch.object(xremap, 'restore_access') as restore, \
                    patch.object(prepare, 'has_keyboard_access', side_effect=[False, True]), \
                    patch.object(prepare, 'request_access', side_effect=grant):
                with self.assertRaisesRegex(ValueError, 'startup errors'):
                    xremap.install()
                restore.assert_called_once()
                self.assertEqual(set(restore.call_args.args[0]), {Path('/dev/null'), Path('/')})

    def test_failed_install_preserves_existing_grant(self):
        with patch.object(prepare, 'has_keyboard_access', return_value=True), \
                patch.object(xremap, 'restore_access') as restore:
            with self.assertRaisesRegex(ValueError, 'startup errors'):
                xremap.install()
            restore.assert_not_called()


class SummaryTests(unittest.TestCase):
    def test_locked_session_stops_before_package_or_desktop_changes(self):
        with patch.object(prepare.os, 'geteuid', return_value=1000), \
                patch.object(prepare.sys, 'argv', ['prepare', '--apply', 'vitals', 'bash-customs']), \
                patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '(true,)')) as call, \
                patch.object(prepare, 'prepare') as plan:
            with self.assertRaisesRegex(SystemExit, 'Unlock your GNOME desktop'):
                prepare.main()
            self.assertIn('org.gnome.ScreenSaver.GetActive', call.call_args.args[0])
            plan.assert_not_called()

    def test_partial_install_fails_without_losing_independent_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            for name, body in {
                    'gnome-extensions': 'exit 0',
                    'gdbus': 'echo "cancelled"',
                    'dconf': 'test "$1" = dump || exit 1',
                    'dpkg-query': 'echo installed',
                    'sudo': 'exit 1',
            }.items():
                command = home / name
                command.write_text('#!/bin/sh\n' + body + '\n')
                command.chmod(0o755)
            env = dict(os.environ, HOME=tmp, XDG_STATE_HOME=tmp, XDG_CONFIG_HOME=tmp,
                       PATH=tmp + ':' + os.environ['PATH'])
            result = subprocess.run(['bash', 'install.sh', 'arcmenu', 'bash-customs', '--apply'],
                                    env=env, text=True, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('Applied: 1 of 2', result.stdout)
            self.assertIn('Skipped: 0  Failed: 1', result.stdout)
            self.assertIn('Failed arcmenu:', result.stderr)
            self.assertIn('BEGIN FW16 bash-customs', (home / '.bashrc').read_text())
