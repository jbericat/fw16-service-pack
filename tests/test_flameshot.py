# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Guard the pinned Flameshot build and bundled pin-window extension install."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from installer import packages, prepare

ROOT = Path(__file__).resolve().parents[1]
PIN_UUID = 'flameshot-pin@fw16-service-pack'
PIN_SOURCE = ROOT / 'fw16-macos-desktop/extensions' / PIN_UUID


class FlameshotExtensionTests(unittest.TestCase):
    def test_bundled_extension_targets_gnome_50_and_pin_windows(self):
        metadata = json.loads((PIN_SOURCE / 'metadata.json').read_text())
        self.assertEqual(metadata['uuid'], PIN_UUID)
        self.assertIn('50', metadata['shell-version'])
        script = (PIN_SOURCE / 'extension.js').read_text()
        self.assertIn("const PIN_TITLE = 'flameshot-pin'", script)
        self.assertIn('window.get_title() !== PIN_TITLE', script)
        self.assertIn('window.make_above()', script)
        self.assertIn('window.stick()', script)
        self.assertIn("'notify::title'", script)
        self.assertIn("'workspace-changed'", script)
        self.assertIn("'notify::monitor'", script)
        self.assertIn('_queueApply(window, state)', script)
        self.assertIn('GLib.source_remove(state.timeoutId)', script)
        self.assertEqual(prepare.LOCAL_EXTENSIONS[PIN_UUID][0], PIN_SOURCE)

    def test_pin_patch_handles_zoom_drag_and_double_click(self):
        patch = (ROOT / 'workstation-toolset/flameshot/pin-zoom-flicker.patch').read_text()
        self.assertIn('constexpr qreal STEP = 0.035;', patch)
        self.assertIn('e->button() == Qt::LeftButton', patch)
        self.assertIn('mouseDoubleClickEvent', patch)
        self.assertIn('ConfigHandler().copyOnDoubleClick()', patch)
        self.assertIn('closePin();', patch)

    def test_preferences_persist_color_scheme(self):
        preferences = (ROOT / 'workstation-toolset/flameshot/preferences.ini').read_text()
        self.assertIn('uiColor=#cecece', preferences)
        self.assertIn('contrastUiColor=#ffffff', preferences)

    def test_extension_preset_enables_bundled_extension(self):
        preset = (ROOT / 'fw16-macos-desktop/preferences/gnome-extensions.ini').read_text()
        line = next(line for line in preset.splitlines()
                    if line.startswith('enabled-extensions='))
        self.assertIn(f"'{PIN_UUID}'", line)


class LocalExtensionInstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.dict(os.environ, {'XDG_DATA_HOME': str(self.root)}))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.target = self.root / 'gnome-shell/extensions' / PIN_UUID

    def test_install_is_idempotent_and_private_files_are_readable(self):
        self.assertFalse(prepare.local_extension_current(PIN_UUID))
        self.assertTrue(prepare.install_local_extension(PIN_UUID))
        self.assertTrue(prepare.local_extension_current(PIN_UUID))
        self.assertFalse(prepare.install_local_extension(PIN_UUID))
        self.assertEqual((self.target / 'metadata.json').read_text(),
                         (PIN_SOURCE / 'metadata.json').read_text())
        self.assertEqual((self.target / 'extension.js').stat().st_mode & 0o777, 0o644)

    def test_enable_local_extension_updates_enabled_and_disabled_lists(self):
        calls = []

        def run(args, **kwargs):
            calls.append(args)
            if args[:2] == ['gsettings', 'get']:
                value = (f"['existing', '{PIN_UUID}']" if args[-1] == 'disabled-extensions'
                         else "['existing']")
                return subprocess.CompletedProcess(args, 0, stdout=value)
            return subprocess.CompletedProcess(args, 0)

        with patch.object(prepare.subprocess, 'run', side_effect=run):
            prepare.enable_local_extension(PIN_UUID)
        self.assertIn(['gsettings', 'set', 'org.gnome.shell', 'enabled-extensions',
                       f"['existing', '{PIN_UUID}']"], calls)
        self.assertIn(['gsettings', 'set', 'org.gnome.shell', 'disabled-extensions',
                       "['existing']"], calls)

    def test_check_previews_without_writing(self):
        failed = {}
        prepare.ensure_local_extensions(['flameshot'], False, lambda key, reason: failed.update({key: reason}))
        self.assertFalse(self.target.exists())
        self.assertFalse(failed)

    def test_apply_copies_and_enables(self):
        failed = {}

        def run(args, **kwargs):
            if args[:2] == ['gsettings', 'get']:
                value = "['existing']" if args[-1] == 'enabled-extensions' else '[]'
                return subprocess.CompletedProcess(args, 0, stdout=value)
            return subprocess.CompletedProcess(args, 0)

        with patch.object(prepare.subprocess, 'run', side_effect=run):
            prepare.ensure_local_extensions(['flameshot'], True,
                                            lambda key, reason: failed.update({key: reason}))
        self.assertFalse(failed)
        self.assertTrue(prepare.local_extension_current(PIN_UUID))

    def test_bad_target_fails_selected_feature(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_text('not a directory')
        failed = {}
        prepare.ensure_local_extensions(['flameshot'], True,
                                        lambda key, reason: failed.update({key: reason}))
        self.assertIn('flameshot', failed)
        self.assertIn('Cannot manage local extension', failed['flameshot'])


class FlameshotPackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.dict(os.environ, {'XDG_DATA_HOME': str(self.root)}))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.enterContext(patch.object(packages.platform, 'machine', return_value='x86_64'))
        self.enterContext(patch.object(packages.platform, 'freedesktop_os_release',
                                       return_value={'VERSION_CODENAME': 'resolute'}))

    def test_build_dependencies_are_required(self):
        with patch.object(packages.shutil, 'which', return_value=None), \
                patch.object(packages, 'installed', return_value=False):
            missing = packages.missing_packages({'flameshot-settings'})
        for package in ('cmake', 'g++', 'patch', 'qt6-base-dev', 'qt6-l10n-tools',
                        'qt6-svg-dev', 'qt6-tools-dev', 'qt6-tools-dev-tools'):
            self.assertIn(package, missing)

    def test_patched_version_is_skipped_and_sorts_above_old_artifact(self):
        with patch.object(packages, 'package_version', return_value=packages.FLAMESHOT_VERSION), \
                patch.object(packages, 'version_at_least', return_value=True), \
                patch.object(packages, 'apt') as apt, \
                patch.object(packages.urllib.request, 'urlopen') as urlopen:
            packages.flameshot(True)
        apt.assert_not_called()
        urlopen.assert_not_called()
        self.assertEqual(subprocess.run(
            ['dpkg', '--compare-versions', packages.FLAMESHOT_VERSION, 'gt', '15.0.0-1']
        ).returncode, 0)

    def test_check_previews_without_building_or_downloading(self):
        with patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages, 'build_flameshot') as build, \
                patch.object(packages.urllib.request, 'urlopen') as urlopen, \
                patch.object(packages, 'apt') as apt:
            packages.flameshot(False)
        build.assert_not_called()
        urlopen.assert_not_called()
        apt.assert_not_called()

    def test_bad_source_digest_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'flameshot.tar.gz'
            with patch.object(packages.urllib.request, 'urlopen',
                              return_value=io.BytesIO(b'bad archive')):
                with self.assertRaisesRegex(ValueError, 'SHA-256'):
                    packages.verified_archive('https://example.invalid/src', '0' * 64,
                                              target, 'Flameshot')
            self.assertTrue(target.exists())

    def test_source_build_produces_patched_deb(self):
        real_run = subprocess.run
        calls = []

        def run(args, **kwargs):
            calls.append(args)
            if args[0] == 'patch':
                return subprocess.CompletedProcess(args, 0)
            if args[0] == 'cmake':
                if '--install' in args:
                    stage = Path(kwargs['env']['DESTDIR']) / 'usr'
                    (stage / 'share/flameshot').mkdir(parents=True)
                    (stage / 'share/flameshot/pin.txt').write_text('pin zoom')
                    (stage / 'include').mkdir()
                    (stage / 'lib').mkdir()
                return subprocess.CompletedProcess(args, 0)
            return real_run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)

        def extract(archive, destination, label):
            destination.mkdir()
            root = destination / f'{label}-root'
            root.mkdir()
            return root

        with patch.object(packages, 'verified_archive') as verified, \
                patch.object(packages, 'extract_archive', side_effect=extract), \
                patch.object(packages.subprocess, 'run', side_effect=run):
            package = packages.build_flameshot(Path(self.root))
        self.assertEqual(verified.call_count, 3)
        self.assertTrue(package.is_file())
        self.assertIn(['patch', '-p1', '-i', str(packages.FLAMESHOT_PATCH)], calls)
        configure = next(call for call in calls if call[0] == 'cmake' and '-S' in call)
        self.assertIn('-DFETCHCONTENT_FULLY_DISCONNECTED=ON', configure)
        self.assertIn('-DUSE_BUNDLED_KDSINGLEAPPLICATION=ON', configure)
        self.assertTrue(any(arg.startswith('-DFETCHCONTENT_SOURCE_DIR_QTCOLORWIDGETS=')
                            for arg in configure))
        self.assertTrue(any(arg.startswith('-DFETCHCONTENT_SOURCE_DIR_KDSINGLEAPPLICATION=')
                            for arg in configure))
        self.assertEqual(subprocess.check_output(
            ['dpkg-deb', '-f', package, 'Package'], text=True).strip(), 'flameshot')
        self.assertEqual(subprocess.check_output(
            ['dpkg-deb', '-f', package, 'Version'], text=True).strip(),
            packages.FLAMESHOT_VERSION)
        contents = subprocess.check_output(['dpkg-deb', '-c', package], text=True)
        self.assertIn('/usr/share/flameshot/pin.txt', contents)
        self.assertNotIn('/usr/include', contents)
        self.assertNotIn('/usr/lib', contents)

    def test_apply_builds_and_stages_deb(self):
        def build(directory):
            package = directory / 'flameshot.deb'
            package.write_bytes(b'built flameshot')
            return package

        def dpkg(args, **kwargs):
            return 'flameshot' if args[-1] == 'Package' else packages.FLAMESHOT_VERSION

        def inspect(paths, apply):
            staged = Path(paths[0])
            self.assertEqual(staged.name, 'flameshot.deb')
            self.assertEqual(staged.read_bytes(), b'built flameshot')
            self.assertEqual(staged.parent.stat().st_mode & 0o777, 0o711)
            self.assertEqual(staged.stat().st_mode & 0o777, 0o644)
            self.assertTrue(apply)

        with patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages, 'build_flameshot', side_effect=build) as build_mock, \
                patch.object(packages.subprocess, 'check_output', side_effect=dpkg), \
                patch.object(packages, 'apt', side_effect=inspect) as apt:
            packages.flameshot(True)
        build_mock.assert_called_once()
        apt.assert_called_once()

    def test_build_failure_never_installs(self):
        with patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages, 'build_flameshot', side_effect=ValueError('build failed')), \
                patch.object(packages, 'apt') as apt:
            with self.assertRaisesRegex(ValueError, 'build failed'):
                packages.flameshot(True)
        apt.assert_not_called()

    def test_local_override_takes_precedence_without_download(self):
        local = self.root / 'fw16-service-pack/packages/flameshot.deb'
        local.parent.mkdir(parents=True)
        local.write_bytes(b'local flameshot')
        local.chmod(0o600)

        def inspect(paths, apply):
            staged = Path(paths[0])
            self.assertEqual(staged.read_bytes(), b'local flameshot')
            self.assertEqual(local.stat().st_mode & 0o777, 0o600)

        with patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages, 'build_flameshot') as build, \
                patch.object(packages.urllib.request, 'urlopen') as urlopen, \
                patch.object(packages.subprocess, 'check_output', return_value='flameshot'), \
                patch.object(packages, 'apt', side_effect=inspect) as apt:
            packages.flameshot(True)
        build.assert_not_called()
        urlopen.assert_not_called()
        apt.assert_called_once()

    def test_other_ubuntu_release_is_refused(self):
        with patch.object(packages.platform, 'freedesktop_os_release',
                          return_value={'VERSION_CODENAME': 'other'}), \
                patch.object(packages, 'package_version', return_value=None), \
                patch.object(packages, 'apt') as apt:
            with self.assertRaisesRegex(ValueError, 'Ubuntu 26.04'):
                packages.flameshot(True)
        apt.assert_not_called()
