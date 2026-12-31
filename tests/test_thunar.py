# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Thunar xfconf preference snapshot tests."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ElementTree

from installer import thunar


class ThunarPreferencesTests(unittest.TestCase):
    def test_snapshot_contains_stable_layout_preferences(self):
        settings = dict((name, (value_type, value)) for name, value_type, value in thunar.preferences())
        self.assertEqual(settings['/last-show-hidden'], ('bool', 'true'))
        self.assertEqual(settings['/last-image-preview-visible'], ('bool', 'true'))
        self.assertEqual(settings['/last-menubar-visible'], ('bool', 'false'))
        self.assertEqual(settings['/misc-status-bar-active-info'], ('uint', '15'))
        self.assertIn('menu:1', settings['/last-toolbar-items'][1])
        self.assertIn('uca-action-1716144420925968-1:1', settings['/last-toolbar-items'][1])
        self.assertNotIn('/last-window-width', settings)
        self.assertNotIn('/last-separator-position', settings)

    def test_bad_snapshot_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'preferences.xml'
            with patch.object(thunar, 'SOURCE', source):
                source.write_text('<channel name="other"/>')
                with self.assertRaisesRegex(ValueError, 'Unexpected Thunar'):
                    thunar.preferences()
                source.write_text('<channel name="thunar"><property name="x" type="empty"/></channel>')
                with self.assertRaisesRegex(ValueError, 'Invalid Thunar'):
                    thunar.preferences()

    def test_setting_changes_and_apply(self):
        current = {'/last-show-hidden': 'false'}
        calls = []

        def run(command, **kwargs):
            calls.append(command)
            property_name = command[command.index('-p') + 1]
            if '-s' in command:
                current[property_name] = command[-1]
                return subprocess.CompletedProcess(command, 0, '', '')
            if property_name in current:
                return subprocess.CompletedProcess(command, 0, current[property_name] + '\n', '')
            return subprocess.CompletedProcess(
                command, 1, '', f'Property "{property_name}" does not exist on channel "thunar".')

        with patch.object(thunar.subprocess, 'run', side_effect=run):
            changes = thunar.setting_changes()
            self.assertTrue(any(name == '/last-show-hidden' and value == 'true'
                                for name, _, value in changes))
            self.assertIn(('/last-show-hidden', 'bool', 'true'), changes)
            updated = thunar.apply_settings()
            self.assertEqual(updated, len(changes))
            self.assertEqual(thunar.setting_changes(), [])
        self.assertIn(['xfconf-query', '-c', 'thunar', '-p', '/last-show-hidden', '-s', 'true'], calls)
        self.assertTrue(any('-n' in call and '-t' in call for call in calls))

    def test_file_manager_defaults_merge_and_apply(self):
        import contextlib
        import io
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / '.config'
            data = root / '.local/share'
            state = root / '.local/state'
            portals = config / 'xdg-desktop-portal/portals.conf'
            portals.parent.mkdir(parents=True)
            portals.write_text(
                '[preferred]\n'
                'custom=keep\n'
                'org.freedesktop.impl.portal.FileChooser=gnome;\n')
            mime = {'default': 'org.gnome.Nautilus.desktop'}

            def run(command, **kwargs):
                if command[:2] == ['xdg-mime', 'query']:
                    return subprocess.CompletedProcess(command, 0, mime['default'] + '\n', '')
                if command[:2] == ['xdg-mime', 'default']:
                    mime['default'] = command[2]
                    return subprocess.CompletedProcess(command, 0, '', '')
                raise AssertionError(command)

            environment = {
                'XDG_CONFIG_HOME': str(config),
                'XDG_DATA_HOME': str(data),
                'XDG_STATE_HOME': str(state),
            }
            with patch.dict(os.environ, environment), \
                    patch.object(thunar.subprocess, 'run', side_effect=run), \
                    contextlib.redirect_stdout(io.StringIO()):
                changes = thunar.file_changes()
                self.assertEqual(set(changes), {
                    portals,
                    data / 'dbus-1/services/org.freedesktop.FileManager1.service',
                })
                self.assertTrue(thunar.default_file_manager_needed())
                updated = thunar.apply_file_manager()
                self.assertEqual(updated, 3)
                self.assertFalse(thunar.default_file_manager_needed())
                self.assertEqual(thunar.file_changes(), {})
            content = portals.read_text()
            self.assertIn('custom=keep', content)
            self.assertIn('org.freedesktop.impl.portal.FileChooser=gtk;', content)
            service = (data / 'dbus-1/services/org.freedesktop.FileManager1.service').read_text()
            self.assertIn('Exec=/usr/bin/Thunar --gapplication-service', service)
            self.assertEqual(mime['default'], 'thunar.desktop')


if __name__ == '__main__':
    unittest.main()
