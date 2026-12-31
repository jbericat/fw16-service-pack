# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Guard the pinned Orbit global-menu daemon build and staging."""
import contextlib
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from installer import packages


def archive_bytes():
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode='w:gz') as tarball:
        directory = tarfile.TarInfo('orbit-global-menu-pinned')
        directory.type = tarfile.DIRTYPE
        tarball.addfile(directory)
        makefile = tarfile.TarInfo('orbit-global-menu-pinned/Makefile')
        makefile.size = len(b'all:\n')
        tarball.addfile(makefile, io.BytesIO(b'all:\n'))
    return archive.getvalue()


class GlobalMenuPackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.dict(os.environ, {'XDG_DATA_HOME': str(self.root)}))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_installed_daemon_is_skipped(self):
        with patch.object(packages.shutil, 'which', return_value='/usr/bin/global-menu'), \
                patch.object(packages, 'installed', return_value=False), \
                patch.object(packages, 'apt') as apt, \
                patch.object(packages.urllib.request, 'urlopen') as urlopen:
            packages.global_menu(True)
        apt.assert_not_called()
        urlopen.assert_not_called()

    def test_check_previews_without_building(self):
        with patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False), \
                patch.object(packages, 'apt') as apt, \
                patch.object(packages.urllib.request, 'urlopen') as urlopen, \
                patch.object(packages.subprocess, 'run') as run:
            packages.global_menu(False)
        apt.assert_not_called()
        urlopen.assert_not_called()
        run.assert_not_called()

    def test_archive_is_verified_built_and_staged(self):
        content = archive_bytes()
        pinned = (packages.GLOBAL_MENU[0], hashlib.sha256(content).hexdigest())
        deb = b'built global-menu deb'

        def run(args, **kwargs):
            self.assertEqual(args, ['make', 'build'])
            self.assertEqual(Path(kwargs['cwd']).name, 'orbit-global-menu-pinned')
            (Path(kwargs['cwd']) / 'global-menu_1.2.0_all.deb').write_bytes(deb)
            return subprocess.CompletedProcess(args, 0)

        def dpkg(args, **kwargs):
            return 'global-menu' if args[-1] == 'Package' else '1.2.0'

        def inspect(paths, apply, recommends=True):
            staged = Path(paths[0])
            self.assertEqual(staged.read_bytes(), deb)
            self.assertEqual(staged.parent.stat().st_mode & 0o777, 0o711)
            self.assertEqual(staged.stat().st_mode & 0o777, 0o644)
            self.assertTrue(apply)
            self.assertFalse(recommends)

        with patch.object(packages, 'GLOBAL_MENU', pinned), \
                patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False), \
                patch.object(packages.urllib.request, 'urlopen',
                             return_value=io.BytesIO(content)), \
                patch.object(packages.subprocess, 'check_output', side_effect=dpkg), \
                patch.object(packages.subprocess, 'run', side_effect=run), \
                patch.object(packages, 'apt', side_effect=inspect) as apt:
            packages.global_menu(True)
        apt.assert_called_once()

    def test_bad_archive_digest_is_refused(self):
        content = archive_bytes()
        pinned = (packages.GLOBAL_MENU[0], '0' * 64)
        with patch.object(packages, 'GLOBAL_MENU', pinned), \
                patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False), \
                patch.object(packages.urllib.request, 'urlopen',
                             return_value=io.BytesIO(content)), \
                patch.object(packages.subprocess, 'run') as run, \
                patch.object(packages, 'apt') as apt:
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                packages.global_menu(True)
        run.assert_not_called()
        apt.assert_not_called()

    def test_local_override_takes_precedence_without_download(self):
        local = self.root / 'fw16-service-pack/packages/global-menu.deb'
        local.parent.mkdir(parents=True)
        local.write_bytes(b'local global-menu')
        local.chmod(0o600)

        def inspect(paths, apply, recommends=True):
            staged = Path(paths[0])
            self.assertEqual(staged.read_bytes(), b'local global-menu')
            self.assertEqual(local.stat().st_mode & 0o777, 0o600)
            self.assertFalse(recommends)

        with patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False), \
                patch.object(packages.urllib.request, 'urlopen') as urlopen, \
                patch.object(packages.subprocess, 'check_output', return_value='global-menu'), \
                patch.object(packages, 'apt', side_effect=inspect) as apt:
            packages.global_menu(True)
        urlopen.assert_not_called()
        apt.assert_called_once()

    def test_unexpected_package_is_refused(self):
        local = self.root / 'fw16-service-pack/packages/global-menu.deb'
        local.parent.mkdir(parents=True)
        local.write_bytes(b'wrong package')
        with patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False), \
                patch.object(packages.subprocess, 'check_output', return_value='other'), \
                patch.object(packages, 'apt') as apt:
            with self.assertRaisesRegex(ValueError, 'Unexpected package'):
                packages.global_menu(True)
        apt.assert_not_called()
