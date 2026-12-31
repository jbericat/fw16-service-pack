# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test PAM fingerprint handling without touching the host."""
import contextlib
import io
import os
from pathlib import Path
import pwd
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from installer import system


class FingerprintCheckTests(unittest.TestCase):
    def test_check_requires_reader_and_reports_enrollment(self):
        enrolled = ('found 1 devices\nDevice at /net/reactivated/Fprint/Device/0\n'
                    'Fingerprints for user beri on Goodix MOC Fingerprint Sensor (press):\n'
                    ' - #0: right-index-finger\n')
        user = pwd.getpwuid(os.getuid()).pw_name
        with patch.object(system.shutil, 'which', return_value='/usr/bin/tool'), \
                patch.object(system.subprocess, 'run',
                             return_value=subprocess.CompletedProcess([], 0, enrolled, '')) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            system.check_feature('fingerprint-auth')
        run.assert_called_once_with(['fprintd-list', user], text=True, capture_output=True)
        with patch.object(system.shutil, 'which', return_value='/usr/bin/tool'), \
                patch.object(system.subprocess, 'run',
                             return_value=subprocess.CompletedProcess([], 0, 'found 0 devices\n', '')), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, 'No fingerprint reader'):
                system.check_feature('fingerprint-auth')
        no_enrollment = 'found 1 devices\nFingerprints for user beri on Goodix MOC Fingerprint Sensor (press):\n'
        output = io.StringIO()
        with patch.object(system.shutil, 'which', return_value='/usr/bin/tool'), \
                patch.object(system.subprocess, 'run',
                             return_value=subprocess.CompletedProcess([], 0, no_enrollment, '')), \
                contextlib.redirect_stdout(output):
            system.check_feature('fingerprint-auth')
        self.assertIn('No fingerprint enrolled', output.getvalue())


class FingerprintPamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.files = []
        for relative in ('etc/pam.d/common-auth', 'etc/pam.d/common-account',
                         'etc/pam.d/common-password', 'etc/pam.d/common-session',
                         'etc/pam.d/common-session-noninteractive',
                         'var/lib/pam/auth', 'var/lib/pam/account', 'var/lib/pam/password',
                         'var/lib/pam/session', 'var/lib/pam/session-noninteractive'):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f'original {relative}\n')
            self.files.append(path)
        self.missing = self.root / 'var/lib/pam/seen'
        self.common_auth = self.files[0]
        self.enterContext(patch.object(system, 'PAM_FILES', tuple(self.files) + (self.missing,)))
        self.enterContext(patch.object(system, 'PAM_COMMON_AUTH', self.common_auth))

    def test_snapshot_apply_and_restore_pam_files(self):
        baseline = system.snapshot('fingerprint-auth')
        self.assertIsNone(baseline['files'][str(self.missing)])
        desired = system.desired('fingerprint-auth', 1000)
        self.assertEqual(desired, {'files': {}, 'pam': True})

        def fake_run(*args):
            self.assertEqual(args, ('pam-auth-update', '--enable', 'fprintd'))
            self.common_auth.write_text(
                'auth [success=3 default=ignore] pam_fprintd.so max-tries=1 timeout=10\n'
                'auth [success=2 default=ignore] pam_unix.so nullok try_first_pass\n')
            self.missing.write_text('created\n')

        with patch.object(system, 'run', side_effect=fake_run) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            system.apply_state('fingerprint-auth', desired)
        run.assert_called_once_with('pam-auth-update', '--enable', 'fprintd')
        self.assertIn('pam_fprintd.so', self.common_auth.read_text())
        self.assertTrue(self.missing.exists())
        with patch.object(system, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
            system.apply_state('fingerprint-auth', baseline)
        run.assert_not_called()
        for path in self.files:
            self.assertEqual(path.read_text(), f'original {path.relative_to(self.root)}\n')
        self.assertFalse(self.missing.exists())

    def test_apply_rejects_pam_without_password_fallback(self):
        desired = {'files': {}, 'pam': True}

        def fake_run(*_):
            self.common_auth.write_text('auth required pam_fprintd.so\n')

        with patch.object(system, 'run', side_effect=fake_run), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, 'password fallback'):
                system.apply_state('fingerprint-auth', desired)
