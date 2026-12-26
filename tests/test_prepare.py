"""Simulate first boot and missing devices without changing the test host."""
import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from installer import packages, prepare, system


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
        existing = '\n'.join(set(prepare.PRESET) - {prepare.ARCMENU})
        with patch.object(subprocess, 'check_output', return_value=existing), patch.object(subprocess, 'run') as run:
            ready, skipped, _ = prepare.prepare({'arcmenu', 'extensions', 'workspaces'}, True)
            run.assert_called_once()
            self.assertEqual(set(skipped), {'arcmenu', 'extensions'})
            self.assertEqual(ready, {'workspaces'})
            self.backup.assert_called_once()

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
