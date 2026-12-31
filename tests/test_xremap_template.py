# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Guard the device-specific modifier swap for Mac-layout Logitech keyboards."""
from pathlib import Path
import unittest


class XremapTemplateTests(unittest.TestCase):
    def test_external_mac_keyboard_swaps_command_and_option(self):
        root = Path(__file__).resolve().parents[1] / 'mac-input-map/keyboard/config'
        template = (root / 'xremap.yml.j2').read_text()
        self.assertIn('modmap:', template)
        self.assertIn('Logitech USB Receiver', template)
        self.assertIn('Alt_L: Super_L', template)
        self.assertIn('Super_L: Alt_L', template)
        self.assertIn('Alt_L-Shift-n: C-Shift-n', template)
        self.assertIn('Alt_L-BTN_LEFT: C-BTN_LEFT', template)
        self.assertIn('only: [Thunar, thunar, org.xfce.Thunar, Nautilus, nautilus, org.gnome.Nautilus]', template)
        self.assertIn('--mouse', (root / 'xremap.service').read_text())
        self.assertIn('Enter: F2', template)
        self.assertIn('only: ["/ - Thunar$/"]', template)
        bindings = (root / 'vscode.keybindings.jsonc').read_text()
        self.assertIn('"key": "enter"', bindings)
        self.assertIn('"command": "renameFile"', bindings)
        self.assertIn('filesExplorerFocus && !explorerResourceReadonly && !inputFocus', bindings)
        rule = (Path(__file__).resolve().parents[1] / 'installer/71-fw16-xremap.rules').read_text()
        self.assertIn('ENV{ID_INPUT_MOUSE}=="1"', rule)
