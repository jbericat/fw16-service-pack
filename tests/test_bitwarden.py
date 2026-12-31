# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Guard the pinned Bitwarden Desktop .deb install and staging."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from installer import packages


class BitwardenPackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.dict(os.environ, {'XDG_DATA_HOME': str(self.root)}))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(packages.platform, 'machine', return_value='x86_64'))

    def test_current_version_is_skipped(self):
        with patch.object(packages, 'package_version', return_value='2026.11.2'), \
                patch.object(packages, 'version_at_least', return_value=True), \
                patch.object(packages, 'apt') as apt, \
                patch.object(packages.urllib.request, 'urlopen') as urlopen:
            packages.bitwarden(True)
        apt.assert_not_called()
        urlopen.assert_not_called()

    def test_downloaded_deb_is_verified_and_staged(self):
        deb = b'bitwarden package bytes'
        pinned = (packages.BITWARDEN[0], hashlib.sha256(deb).hexdigest())

        def dpkg(args, **kwargs):
            return 'bitwarden' if args[-1] == 'Package' else '2026.11.2'

        def inspect(paths, apply, recommends=True):
            staged = Path(paths[0])
            self.assertEqual(staged.name, 'bit-Bitwarden-2026.11.2-amd64.deb')
            self.assertEqual(staged.read_bytes(), deb)
            self.assertEqual(staged.parent.stat().st_mode & 0o777, 0o711)
            self.assertEqual(staged.stat().st_mode & 0o777, 0o644)
            self.assertTrue(apply)

        with patch.object(packages, 'BITWARDEN', pinned), \
                patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages.urllib.request, 'urlopen',
                             return_value=io.BytesIO(deb)), \
                patch.object(packages.subprocess, 'check_output', side_effect=dpkg), \
                patch.object(packages, 'apt', side_effect=inspect) as apt:
            packages.bitwarden(True)
        apt.assert_called_once()

    def test_bad_digest_is_refused(self):
        pinned = (packages.BITWARDEN[0], '0' * 64)
        with patch.object(packages, 'BITWARDEN', pinned), \
                patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages.urllib.request, 'urlopen', return_value=io.BytesIO(b'bad')), \
                patch.object(packages, 'apt') as apt:
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                packages.bitwarden(True)
        apt.assert_not_called()

    def test_local_override_takes_precedence_without_download(self):
        local = self.root / 'fw16-service-pack/packages/bitwarden.deb'
        local.parent.mkdir(parents=True)
        local.write_bytes(b'local bitwarden')
        local.chmod(0o600)

        def inspect(paths, apply, recommends=True):
            staged = Path(paths[0])
            self.assertEqual(staged.name, 'bitwarden.deb')
            self.assertEqual(staged.read_bytes(), b'local bitwarden')
            self.assertEqual(local.stat().st_mode & 0o777, 0o600)

        with patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages.urllib.request, 'urlopen') as urlopen, \
                patch.object(packages.subprocess, 'check_output', return_value='bitwarden'), \
                patch.object(packages, 'apt', side_effect=inspect) as apt:
            packages.bitwarden(True)
        urlopen.assert_not_called()
        apt.assert_called_once()

    def test_unexpected_package_or_version_is_refused(self):
        local = self.root / 'fw16-service-pack/packages/bitwarden.deb'
        local.parent.mkdir(parents=True)
        local.write_bytes(b'wrong package')
        with patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages.subprocess, 'check_output', return_value='other'), \
                patch.object(packages, 'apt') as apt:
            with self.assertRaisesRegex(ValueError, 'Unexpected package'):
                packages.bitwarden(True)
        apt.assert_not_called()

    def test_check_previews_without_download(self):
        with patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages.urllib.request, 'urlopen') as urlopen, \
                patch.object(packages, 'apt') as apt:
            packages.bitwarden(False)
        urlopen.assert_not_called()
        apt.assert_not_called()
