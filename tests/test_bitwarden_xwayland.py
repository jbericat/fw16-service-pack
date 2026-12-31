# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Guard the Bitwarden-only XWayland launcher and autostart watcher."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'workstation-toolset/bitwarden'
DESKTOP = SOURCE / 'bitwarden.desktop'
HELPER = SOURCE / 'fw16-bitwarden-autostart'


class BitwardenXWaylandTests(unittest.TestCase):
    def test_desktop_override_runs_only_bitwarden_on_xwayland(self):
        text = DESKTOP.read_text()
        self.assertIn('Exec=/usr/bin/env DISPLAY_MODE=X11 ELECTRON_OZONE_PLATFORM_HINT=x11 '
                      '/opt/Bitwarden/bitwarden %U', text)
        self.assertIn('MimeType=x-scheme-handler/bitwarden;', text)
        self.assertIn('StartupWMClass=bitwarden', text)

    def test_units_install_a_user_path_watcher(self):
        service = (SOURCE / 'fw16-bitwarden-autostart.service').read_text()
        path = (SOURCE / 'fw16-bitwarden-autostart.path').read_text()
        self.assertIn('ExecStart=%h/.local/bin/fw16-bitwarden-autostart', service)
        self.assertIn('PathChanged=%h/.config/autostart', path)
        self.assertIn('Unit=fw16-bitwarden-autostart.service', path)
        self.assertIn('WantedBy=default.target', path)

    def run_helper(self, config):
        env = dict(os.environ, XDG_CONFIG_HOME=str(config))
        return subprocess.run([str(HELPER)], env=env, text=True, capture_output=True, check=True)

    def test_helper_rewrites_regenerated_autostart_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)
            autostart = config / 'autostart'
            autostart.mkdir()
            entry = autostart / 'bitwarden.desktop'
            entry.write_text('[Desktop Entry]\nType=Application\nName=Bitwarden\n'
                             'Exec=/opt/Bitwarden/bitwarden-app --autostart\n'
                             'StartupNotify=false\nTerminal=false\n')
            self.run_helper(config)
            lines = entry.read_text().splitlines()
            self.assertIn('Exec=/usr/bin/env DISPLAY_MODE=X11 '
                          'ELECTRON_OZONE_PLATFORM_HINT=x11 '
                          '/opt/Bitwarden/bitwarden --autostart', lines)
            self.assertIn('Name=Bitwarden', lines)
            self.assertNotIn('Exec=/opt/Bitwarden/bitwarden-app --autostart', lines)
            before = entry.read_text()
            self.run_helper(config)
            self.assertEqual(entry.read_text(), before)

    def test_helper_ignores_missing_or_unrelated_autostart(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp)
            autostart = config / 'autostart'
            autostart.mkdir()
            self.run_helper(config)
            other = autostart / 'other.desktop'
            other.write_text('[Desktop Entry]\nExec=/usr/bin/other --autostart\n')
            self.run_helper(config)
            self.assertIn('Exec=/usr/bin/other --autostart', other.read_text())

    def test_installer_scopes_override_to_bitwarden(self):
        script = (ROOT / 'install.sh').read_text()
        self.assertNotIn('xwayland-menus', script)
        self.assertNotIn('70-orbit-xwayland.conf', script)
        start = script.index("if [[ -v 'selected[bitwarden-desktop]' ]]; then")
        block = script[start:script.index('\nfi\n', start)]
        self.assertIn('workstation-toolset/bitwarden/bitwarden.desktop', block)
        self.assertIn('fw16-bitwarden-autostart.path', block)
        self.assertIn('systemctl --user enable --now fw16-bitwarden-autostart.path', block)
