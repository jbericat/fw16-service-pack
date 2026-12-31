# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test WhiteSur baseline installation, idempotence and restore in a temporary home."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from installer import theme

ROOT = Path(__file__).resolve().parents[1]
SETTING_KEYS = (
    ('org.gnome.desktop.interface', 'gtk-theme'),
    ('org.gnome.desktop.interface', 'icon-theme'),
    ('org.gnome.desktop.interface', 'color-scheme'),
    ('org.gnome.desktop.interface', 'accent-color'),
    ('org.gnome.shell.extensions.user-theme', 'name'),
)


class ThemeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / 'home'
        self.home.mkdir()
        self.config = self.home / '.config'
        self.data = self.home / '.local/share'
        self.state = self.home / '.local/state'
        self.enterContext(patch.dict(os.environ, {
            'HOME': str(self.home),
            'XDG_CONFIG_HOME': str(self.config),
            'XDG_DATA_HOME': str(self.data),
            'XDG_STATE_HOME': str(self.state),
        }))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.settings = {
            ('org.gnome.desktop.interface', 'gtk-theme'): "'Yaru-blue-dark'",
            ('org.gnome.desktop.interface', 'icon-theme'): "'Yaru-blue-dark'",
            ('org.gnome.desktop.interface', 'color-scheme'): "'prefer-dark'",
            ('org.gnome.desktop.interface', 'accent-color'): "'blue'",
            ('org.gnome.shell.extensions.user-theme', 'name'): "''",
        }
        self.settings_sets = []
        self.enterContext(patch.object(theme, '_gsettings_get', side_effect=self.get_setting))
        self.enterContext(patch.object(theme, '_gsettings_set', side_effect=self.set_setting))
        self.build = self.enterContext(patch.object(theme, 'build_assets', side_effect=self.build_assets))

    def get_setting(self, schema, key):
        return self.settings[(schema, key)]

    def set_setting(self, schema, key, value):
        self.settings_sets.append((schema, key, value))
        self.settings[(schema, key)] = value

    def build_assets(self, directory):
        staged = {'themes': {}, 'icons': {}}
        for kind, names in (('themes', theme.THEME_DIRS), ('icons', theme.ICON_DIRS)):
            for name in names:
                path = directory / kind / name
                path.mkdir(parents=True)
                (path / 'sample.txt').write_text(f'{kind}:{name}\n')
                (path / 'sample-link').symlink_to('sample.txt')
                if kind == 'icons':
                    (path / 'apps/scalable').mkdir(parents=True)
                    (path / 'apps/22').mkdir()
                    (path / 'status/16').mkdir(parents=True)
                    (path / 'apps/scalable/org.xfce.thunar.svg').symlink_to('old.svg')
                    (path / 'apps/22/org.xfce.thunar.svg').symlink_to('old.svg')
                    (path / 'apps/scalable/file-manager.svg').write_text('old finder\n')
                    (path / 'apps/22/system-file-manager.svg').write_text('old finder 22\n')
                    (path / 'status/16/image-missing.svg').write_text('old missing\n')
                    (path / 'apps/scalable/old.svg').write_text('old icon\n')
                if kind == 'themes' and name == theme.GTK_THEME:
                    gtk3 = path / 'gtk-3.0'
                    gtk3.mkdir()
                    for entry in theme.GTK3_THEME_FILES:
                        (gtk3 / entry).write_text('/* upstream */\n')
                    gtk4 = path / 'gtk-4.0'
                    gtk4.mkdir()
                    for entry in theme.GTK4_LINKS:
                        (gtk4 / entry).write_text(f'{entry}\n')
                staged[kind][name] = path
        return staged

    def test_install_is_idempotent_and_uninstall_restores_defaults(self):
        theme.install(True)
        self.assertEqual(self.build.call_count, 1)
        theme_dir = self.home / '.themes' / 'WhiteSur-Dark'
        self.assertEqual((theme_dir / 'sample.txt').read_text(), 'themes:WhiteSur-Dark\n')
        self.assertTrue((theme_dir / 'sample-link').is_symlink())
        self.assertTrue((self.data / 'icons/WhiteSur-dark/sample.txt').is_file())
        icon = self.data / 'icons/WhiteSur-dark/apps/scalable/org.xfce.thunar.svg'
        self.assertEqual(icon.read_text(),
                         (theme.ICON_OVERLAY / 'apps/scalable/org.xfce.thunar.svg').read_text())
        self.assertFalse(icon.is_symlink())
        welcome = self.data / 'icons/WhiteSur-dark/status/16/image-missing.svg'
        self.assertEqual(welcome.read_text(),
                         (theme.ICON_OVERLAY / 'status/16/image-missing.svg').read_text())
        nautilus = self.data / 'icons/WhiteSur-dark/apps/scalable/file-manager.svg'
        self.assertEqual(nautilus.read_text(),
                         (theme.ICON_OVERLAY / 'apps/scalable/file-manager.svg').read_text())
        overlay = theme.GTK3_OVERLAY.read_text()
        for entry in theme.GTK3_THEME_FILES:
            self.assertEqual((theme_dir / 'gtk-3.0' / entry).read_text(),
                             '/* upstream */\n' + overlay)
        gtk3_css = self.config / 'gtk-3.0/gtk.css'
        self.assertIn(f'/* BEGIN FW16 {theme.GTK3_CSS_BLOCK} */', gtk3_css.read_text())
        self.assertIn('window.mousepad headerbar', gtk3_css.read_text())
        for name in theme.THEME_DIRS:
            self.assertTrue((self.home / '.themes' / name).is_dir())
        for name in theme.ICON_DIRS:
            self.assertTrue((self.data / 'icons' / name).is_dir())
        gtk4 = self.config / 'gtk-4.0'
        for name in theme.GTK4_LINKS:
            link = gtk4 / name
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), (theme_dir / 'gtk-4.0' / name).resolve())
        self.assertEqual((gtk4 / 'settings.ini').read_text(),
                         '[Settings]\ngtk-application-prefer-dark-theme=1\n')
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'gtk-theme')], "'WhiteSur-Dark'")
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'icon-theme')], "'WhiteSur-dark'")
        self.assertEqual(self.settings[('org.gnome.shell.extensions.user-theme', 'name')], "'WhiteSur-Dark'")
        state_file = self.state / 'fw16-service-pack/theme-state.json'
        self.assertTrue(state_file.is_file())
        self.assertNotIn('backup_dir', state_file.read_text())

        sets = len(self.settings_sets)
        gtk3_before = gtk3_css.read_text()
        theme.install(True)
        self.assertEqual(self.build.call_count, 1)
        self.assertEqual(len(self.settings_sets), sets)
        self.assertEqual(gtk3_css.read_text(), gtk3_before)

        theme.uninstall()
        for name in theme.THEME_DIRS:
            self.assertFalse((self.home / '.themes' / name).exists())
        for name in theme.ICON_DIRS:
            self.assertFalse((self.data / 'icons' / name).exists())
        self.assertFalse(gtk3_css.exists())
        for name in theme.GTK4_LINKS:
            self.assertFalse((gtk4 / name).exists() or (gtk4 / name).is_symlink())
        self.assertFalse((gtk4 / 'settings.ini').exists())
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'gtk-theme')], "'Yaru-blue-dark'")
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'icon-theme')], "'Yaru-blue-dark'")
        self.assertEqual(self.settings[('org.gnome.shell.extensions.user-theme', 'name')], "''")
        self.assertFalse(state_file.exists())

    def test_backs_up_and_restores_existing_theme_files_and_settings(self):
        legacy_theme = self.home / '.themes/WhiteSur-Dark'
        legacy_theme.mkdir(parents=True)
        (legacy_theme / 'custom.txt').write_text('keep me')
        settings_path = self.config / 'gtk-4.0/settings.ini'
        settings_path.parent.mkdir(parents=True)
        original_settings = ("[Settings]\ngtk-theme-name='Custom'\n"
                             "gtk-application-prefer-dark-theme=0\n\n[Extra]\nkeep=1\n")
        settings_path.write_text(original_settings)
        gtk3_path = self.config / 'gtk-3.0/gtk.css'
        gtk3_path.parent.mkdir(parents=True)
        original_gtk3 = '/* user custom rule */\n'
        gtk3_path.write_text(original_gtk3)
        link = self.config / 'gtk-4.0/gtk.css'
        link.symlink_to('/custom/theme.css')
        self.settings[('org.gnome.desktop.interface', 'gtk-theme')] = "'Adwaita'"

        theme.install(True)
        state = theme._load_state(self.state / 'fw16-service-pack/theme-state.json')
        self.assertIn(str(legacy_theme), state['backups'])
        self.assertIn(str(settings_path), state['backups'])
        self.assertIn(str(gtk3_path), state['backups'])
        self.assertIn(str(link), state['backups'])
        self.assertIn(original_gtk3, gtk3_path.read_text())
        self.assertIn('window.mousepad headerbar', gtk3_path.read_text())
        self.assertIn(('org.gnome.desktop.interface', 'gtk-theme'), {
            tuple(identifier.split(' ', 1)) for identifier in state['settings']
        })
        self.assertFalse((legacy_theme / 'custom.txt').exists())
        merged = settings_path.read_text()
        self.assertIn("gtk-theme-name='Custom'", merged)
        self.assertIn('gtk-application-prefer-dark-theme=1', merged)
        self.assertIn('[Extra]\nkeep=1', merged)
        self.assertEqual(link.resolve(), (legacy_theme / 'gtk-4.0/gtk.css').resolve())

        theme.uninstall()
        self.assertEqual((legacy_theme / 'custom.txt').read_text(), 'keep me')
        self.assertFalse((legacy_theme / 'sample.txt').exists())
        self.assertEqual(settings_path.read_text(), original_settings)
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.readlink(link), '/custom/theme.css')
        self.assertEqual(gtk3_path.read_text(), original_gtk3)
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'gtk-theme')], "'Adwaita'")
        self.assertEqual(self.settings[('org.gnome.shell.extensions.user-theme', 'name')], "''")
        self.assertEqual(list((self.home / '.themes').glob('WhiteSur-Dark-*')), [])
        self.assertFalse((self.state / 'fw16-service-pack').exists())

    def test_adopts_matching_manual_installation_without_backup(self):
        theme.install(True)
        state_dir = self.state / 'fw16-service-pack'
        (state_dir / 'theme-state.json').unlink()
        state_dir.rmdir()
        self.settings_sets.clear()
        self.build.reset_mock()
        theme.install(True)
        self.assertEqual(self.build.call_count, 1)
        state = theme._load_state(state_dir / 'theme-state.json')
        self.assertNotIn('backups', state)
        self.assertEqual(self.settings_sets, [])
        theme.uninstall()
        self.assertEqual((self.config / 'gtk-4.0/settings.ini').read_text(),
                         '[Settings]\ngtk-application-prefer-dark-theme=1\n')
        self.assertEqual(self.settings[('org.gnome.desktop.interface', 'gtk-theme')], "'Yaru-blue-dark'")
        self.assertFalse((self.home / '.themes/WhiteSur-Dark').exists())

    def test_icon_overlay_replaces_shared_and_fixed_thunar_icons(self):
        with tempfile.TemporaryDirectory() as tmp:
            staged = {'themes': {}, 'icons': {}}
            for name in theme.ICON_DIRS:
                root = Path(tmp) / name
                (root / 'apps/scalable').mkdir(parents=True)
                (root / 'apps/22').mkdir()
                (root / 'status/16').mkdir(parents=True)
                (root / 'apps/scalable/org.xfce.thunar.svg').symlink_to('old.svg')
                (root / 'apps/22/org.xfce.thunar.svg').symlink_to('old.svg')
                (root / 'apps/scalable/file-manager.svg').write_text('old finder')
                (root / 'apps/22/system-file-manager.svg').write_text('old finder 22')
                (root / 'status/16/image-missing.svg').write_text('old missing')
                (root / 'apps/scalable/old.svg').write_text('old')
                staged['icons'][name] = root
            theme._apply_icon_overlay(staged)
            paths = ('apps/scalable/org.xfce.thunar.svg',
                     'apps/22/org.xfce.thunar.svg',
                     'apps/scalable/file-manager.svg',
                     'apps/22/system-file-manager.svg',
                     'status/16/image-missing.svg')
            for name in theme.ICON_DIRS:
                for path in paths:
                    target = staged['icons'][name] / path
                    expected = (theme.ICON_OVERLAY / path).read_text()
                    self.assertFalse(target.is_symlink())
                    self.assertEqual(target.read_text(), expected)

    def test_gtk3_overlay_appends_to_theme_css_and_skips_missing_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            staged = {'themes': {}, 'icons': {}}
            for name in theme.THEME_DIRS:
                root = Path(tmp) / name
                root.mkdir()
                if name == theme.GTK_THEME:
                    gtk3 = root / 'gtk-3.0'
                    gtk3.mkdir()
                    (gtk3 / 'gtk.css').write_text('/* upstream */')
                    (gtk3 / 'gtk-dark.css').write_text('/* dark */\n')
                staged['themes'][name] = root
            theme._apply_gtk3_overlay(staged)
            overlay = theme.GTK3_OVERLAY.read_text()
            root = staged['themes'][theme.GTK_THEME] / 'gtk-3.0'
            self.assertEqual((root / 'gtk.css').read_text(), '/* upstream */\n' + overlay)
            self.assertEqual((root / 'gtk-dark.css').read_text(), '/* dark */\n' + overlay)
            for name in theme.THEME_DIRS[1:]:
                self.assertFalse((staged['themes'][name] / 'gtk-3.0').exists())
            with patch.object(theme, 'GTK3_OVERLAY', self.root / 'missing.css'):
                with self.assertRaisesRegex(ValueError, 'Missing theme GTK3 overlay'):
                    theme._apply_gtk3_overlay(staged)

    def test_gtk3_managed_css_rejects_broken_markers(self):
        marker = f'/* BEGIN FW16 {theme.GTK3_CSS_BLOCK} */'
        with self.assertRaisesRegex(ValueError, 'Check existing FW16'):
            theme._managed_css(marker + '\n', theme.GTK3_CSS_BLOCK, 'body {}')

    def test_overlay_contents_invalidate_installed_state(self):
        original = theme._pins()
        with tempfile.TemporaryDirectory() as tmp:
            overlay = Path(tmp) / 'gtk.css'
            overlay.write_text('changed')
            with patch.object(theme, 'GTK3_OVERLAY', overlay):
                changed = theme._pins()
        self.assertNotEqual(original['overlay'], changed['overlay'])
        with patch.object(theme, '_overlay_digest', return_value='one'):
            theme.install(True)
        self.assertEqual(self.build.call_count, 1)
        with patch.object(theme, '_overlay_digest', return_value='two'):
            theme.install(True)
        self.assertEqual(self.build.call_count, 2)

    def test_check_previews_without_writing_and_bad_download_is_refused(self):
        theme.install(False)
        self.assertEqual(self.build.call_count, 0)
        self.assertFalse((self.home / '.themes').exists())
        self.assertFalse((self.state / 'fw16-service-pack/theme-state.json').exists())
        with patch.dict(theme.DOWNLOADS, {'bad': ('https://example.invalid/bad.tar.gz', '0' * 64)}), \
                patch.object(theme.urllib.request, 'urlopen', return_value=io.BytesIO(b'bad archive')):
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                theme._download('bad', self.root)


class ThemeSnapshotTests(unittest.TestCase):
    def test_desktop_theme_preferences_and_user_theme_snapshot(self):
        preferences = (ROOT / 'fw16-macos-desktop/theme/preferences.ini').read_text()
        for expected in ("gtk-theme='WhiteSur-Dark'", "icon-theme='WhiteSur-dark'",
                         "color-scheme='prefer-dark'", "accent-color='blue'", "name='WhiteSur-Dark'"):
            self.assertIn(expected, preferences)
        extensions = (ROOT / 'fw16-macos-desktop/preferences/gnome-extensions.ini').read_text()
        enabled = next(line for line in extensions.splitlines()
                       if line.startswith('enabled-extensions='))
        self.assertIn(f"'{theme.USER_THEME}'", enabled)
        desktop = (ROOT / 'fw16-macos-desktop/gnome-desktop.ini').read_text()
        self.assertNotIn('gtk-theme=', desktop)
        self.assertNotIn('icon-theme=', desktop)
        self.assertIn("cursor-theme='Yaru'", desktop)
