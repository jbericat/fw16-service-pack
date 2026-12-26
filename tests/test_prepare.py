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
                             ['ansible-core', 'copyq', 'dconf-cli', 'fontconfig', 'ghostty', 'libglib2.0-bin', 'procps'])
            self.assertEqual(packages.missing_packages({'sleep'}), [])

    def test_apt_refuses_to_install_after_failed_simulation(self):
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)) as run:
            with self.assertRaisesRegex(ValueError, 'simulation failed'):
                packages.apt(['htop'], True)
            self.assertEqual(run.call_count, 1)
            self.assertIn('--no-remove', run.call_args.args[0])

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


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(packages, 'missing_packages', return_value=[]))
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

    def test_check_does_not_write_or_download(self):
        with patch.object(packages, 'installed', return_value=False), \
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
