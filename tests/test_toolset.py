# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux tooling tests use temporary homes and never open desktop applications."""
import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer import toolset


class ToolsetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.config = self.home / '.config'
        self.state = self.home / 'state'
        self.enterContext(patch.object(toolset.shutil, 'which', return_value='/usr/bin/tool'))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def plan(self, *features):
        with patch.object(toolset.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1)):
            return toolset.plan(features, self.home, self.config)

    def test_module_and_cli(self):
        for arg in ('workstation-toolset', '--all'):
            preview = subprocess.check_output(['bash', 'install.sh', arg], text=True)
            self.assertIn('Linux workstation tools', preview)
            for name in toolset.APPS:
                self.assertIn(name, preview)
        preview = subprocess.check_output(['bash', 'install.sh', 'copyq-settings'], text=True)
        self.assertNotIn('GNOME desktop', preview)
        self.assertNotIn('Requires sudo', preview)

    def test_shell_blocks_and_themes(self):
        rc = self.home / '.bashrc'
        rc.write_text('export KEEP=1')
        changes = self.plan('starship', 'bash-customs')
        self.assertEqual(rc.read_text(), 'export KEEP=1')
        toolset.write_changes(changes, self.state)
        self.assertTrue(rc.read_text().startswith('export KEEP=1\n'))
        self.assertEqual(rc.read_text().count('# BEGIN FW16'), 2)
        subprocess.run(['bash', '-n', str(rc)], check=True)
        self.assertFalse(self.plan('bash-customs', 'starship'))
        self.assertEqual(next(self.state.glob('*/.bashrc')).read_text(), 'export KEEP=1')
        prompt = self.config / 'fw16-service-pack/shell/starship/starship.toml'
        self.assertIn('Starship Contributors', (prompt.parent / 'LICENSE-ISC').read_text())
        kube = tomllib.loads(prompt.read_text())['kubernetes']
        self.assertIn('$context', kube['format'])
        self.assertIn('$namespace', kube['format'])
        self.assertFalse((self.config / 'starship.toml').exists())

    def test_independent_desktop_preferences(self):
        before = {
            'ghostty/config.ghostty': 'keybind = alt+t=new_tab\n',
            'copyq/copyq.conf': '[Options]\nmaxitems=123\n[Plugins]\nkey=local\n[Tabs]\nvalue=local\n',
            'copyq/copyq-commands.ini': '[Commands]\n1\\Name=Local command\n1\\Command=touch /tmp/keep\n',
            'flameshot/flameshot.ini': '[General]\nsavePath=/my/screens\n[Shortcuts]\nOTHER=Alt+A\n',
        }
        for name, text in before.items():
            path = self.config / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        features = ('copyq-settings', 'flameshot-settings', 'ghostty-style')
        changes = self.plan(*features)
        self.assertEqual(len(changes), 7)
        toolset.write_changes(changes, self.state)
        self.assertFalse(self.plan(*features))
        for name, text in before.items():
            for line in text.splitlines():
                self.assertIn(line, (self.config / name).read_text().splitlines())
        self.assertIn('autostart=true', (self.config / 'copyq/copyq.conf').read_text())
        self.assertIn('css_template_items=fw16-items', (self.config / 'copyq/copyq.conf').read_text())
        theme = (self.config / 'copyq/themes/fw16-items.css').read_text()
        self.assertIn('#dockWidgetItemPreview', theme)
        self.assertIn('#1c1c1c', theme)
        commands = (self.config / 'copyq/copyq-commands.ini').read_text()
        self.assertIn('2\\InternalId=fw16_wayland_paste', commands)
        self.assertIn('3\\InternalId=fw16_preview_default', commands)
        self.assertIn('4\\InternalId=fw16_highlight_code', commands)
        self.assertIn('2\\IsScript=true', commands)
        self.assertIn('size=4', commands.splitlines())
        self.assertNotIn('TAKE_SCREENSHOT', (self.config / 'flameshot/flameshot.ini').read_text())
        self.assertTrue((self.config / 'autostart/copyq.desktop').exists())
        self.assertTrue((self.config / 'autostart/flameshot.desktop').exists())
        self.assertFalse((self.home / '.bashrc').exists())

    def test_launcher_features_install_only_autostart(self):
        changes = self.plan('copyq', 'flameshot')
        paths = {path.relative_to(self.config).as_posix() for path in changes}
        self.assertEqual(paths, {'autostart/copyq.desktop', 'autostart/flameshot.desktop'})
        self.assertIn('Exec=copyq', changes[self.config / 'autostart/copyq.desktop'])
        self.assertIn('Exec=flameshot', changes[self.config / 'autostart/flameshot.desktop'])
        self.assertFalse((self.config / 'copyq').exists())
        self.assertFalse((self.config / 'flameshot').exists())

    def test_mousepad_theme_and_preferences(self):
        changes = self.plan('mousepad-settings')
        theme = self.home / '.local/share/gtksourceview-4/styles/fw16-whitesur-dark.xml'
        self.assertEqual(set(changes), {theme})
        self.assertIn('id="fw16-whitesur-dark"', changes[theme])
        self.assertIn('<style name="selection" foreground="white" background="accent"/>', changes[theme])
        toolset.write_changes(changes, self.state)
        self.assertFalse(self.plan('mousepad-settings'))
        prefs = toolset.mousepad_preferences()
        self.assertEqual(prefs['org.xfce.mousepad.preferences.view']['color-scheme'], "'fw16-whitesur-dark'")
        self.assertEqual(prefs['org.xfce.mousepad.preferences.view']['font-name'], "'DejaVu Sans Mono 13'")
        self.assertEqual(prefs['org.xfce.mousepad.preferences.view']['show-line-numbers'], 'true')

    def test_mousepad_settings_apply(self):
        changes = [
            ('org.xfce.mousepad.preferences.view', 'color-scheme', "'fw16-whitesur-dark'"),
            ('mime', 'text/plain', toolset.MOUSEPAD_DESKTOP),
        ]
        with patch.object(toolset, 'mousepad_setting_changes', side_effect=[changes, []]) as planned, \
                patch.object(toolset.subprocess, 'run') as run:
            toolset.apply_mousepad_settings()
        self.assertEqual(planned.call_count, 2)
        self.assertEqual([call.args[0] for call in run.call_args_list], [
            ['gsettings', 'set', 'org.xfce.mousepad.preferences.view',
             'color-scheme', "'fw16-whitesur-dark'"],
            ['xdg-mime', 'default', toolset.MOUSEPAD_DESKTOP, 'text/plain'],
        ])

    def test_missing_mousepad_refused(self):
        with patch.object(toolset.shutil, 'which',
                          side_effect=lambda name: None if name == 'mousepad' else '/usr/bin/tool'):
            with self.assertRaisesRegex(ValueError, 'Install mousepad'):
                toolset.plan(['mousepad-settings'], self.home, self.config)

    def test_copyq_theme_matches_whitesur_palette(self):
        changes = self.plan('copyq-settings')
        content = changes[self.config / 'copyq/copyq.conf']
        lines = content.splitlines()
        for expected in ('alt_bg=#2c2c2c', 'bg=#242424', 'edit_bg=#242424', 'edit_fg=#dedede',
                         'fg=#dedede', 'find_bg=#274578', 'find_fg=#ffffff',
                         'notes_bg=#2a2a2a', 'notes_fg=#d3d7df',
                         'notification_bg=#333333', 'notification_fg=#dedede',
                         'sel_bg=#0860F2', 'sel_fg=#ffffff'):
            self.assertIn(expected, lines)
        for color in ('#002b36', '#073642', '#93a1a1', '#2aa198', '#b58900', '#ce4d17'):
            self.assertNotIn(color, content)
        for chrome in ('#242424', '#2c2c2c', '#333333', '#373737'):
            self.assertIn(chrome, content)
        self.assertIn('hide_toolbar=true', lines)
        self.assertIn('css_template_items=fw16-items', lines)
        self.assertTrue(any(line.startswith('font="RobotoMono Nerd Font,11,') for line in lines))
        theme = changes[self.config / 'copyq/themes/fw16-items.css']
        self.assertIn('#dockWidgetItemPreview', theme)
        self.assertIn('#1c1c1c', theme)
        commands = changes[self.config / 'copyq/copyq-commands.ini']
        self.assertIn('1\\InternalId=fw16_wayland_paste', commands)
        self.assertIn('2\\InternalId=fw16_preview_default', commands)
        self.assertIn('3\\InternalId=fw16_highlight_code', commands)
        self.assertIn('3\\Display=true', commands)
        self.assertIn('preview(true)', commands)
        self.assertIn('HtmlFormatter(noclasses=True, style=', commands)
        self.assertIn('monokai', commands)
    def test_running_app_and_symlink_refused(self):
        with patch.object(toolset.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)):
            with self.assertRaisesRegex(ValueError, 'Quit copyq'):
                toolset.plan(['copyq-settings'], self.home, self.config)
        (self.home / '.bashrc').symlink_to('managed-by-dotfiles')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.plan('bash-customs')
        self.assertFalse(self.config.exists())

    def test_command_change_also_requires_copyq_quit(self):
        changes = self.plan('copyq-settings')
        toolset.write_changes(changes, self.state)
        (self.config / 'copyq/copyq-commands.ini').unlink()
        with patch.object(toolset.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)):
            with self.assertRaisesRegex(ValueError, 'Quit copyq'):
                toolset.plan(['copyq-settings'], self.home, self.config)

    def test_missing_ydotool_refused(self):
        with patch.object(toolset.shutil, 'which',
                          side_effect=lambda name: None if name == 'ydotool' else '/usr/bin/tool'):
            with self.assertRaisesRegex(ValueError, 'Install ydotool'):
                toolset.plan(['copyq-settings'], self.home, self.config)


class CopyQCommandMergeTests(unittest.TestCase):
    def setUp(self):
        self.command = toolset.copyq_paste_command()

    def test_creates_idempotent_command(self):
        merged = toolset.merge_copyq_commands('', self.command)
        self.assertTrue(merged.startswith('[Commands]\n'))
        self.assertIn('1\\InternalId=fw16_wayland_paste', merged)
        self.assertIn('1\\IsScript=true', merged)
        self.assertIn('1\\Name=Wayland paste (ydotool)', merged)
        self.assertIn('1\\Command="global.paste = function () {', merged)
        self.assertIn('size=1', merged.splitlines())
        self.assertEqual(toolset.merge_copyq_commands(merged, self.command), merged)

    def test_replaces_managed_entry_and_preserves_local_commands(self):
        existing = (
            '[Commands]\n'
            '1\\Command=copyq: plugins.itempinned.pin()\n'
            '1\\InternalId=copyq_pinned_pin\n'
            '1\\Name=Pin\n'
            '2\\Command="global.paste = old();"\n'
            '2\\InternalId=fw16_wayland_paste\n'
            '2\\IsScript=true\n'
            '2\\Match=[object Object]\n'
            '2\\Name=Old paste\n'
            '2\\Window=[object Object]\n'
            'size=2\n'
        )
        merged = toolset.merge_copyq_commands(existing, self.command)
        self.assertIn('1\\Command=copyq: plugins.itempinned.pin()', merged)
        self.assertIn('1\\InternalId=copyq_pinned_pin', merged)
        self.assertIn('2\\InternalId=fw16_wayland_paste', merged)
        self.assertIn('2\\Name=Wayland paste (ydotool)', merged)
        self.assertNotIn('[object Object]', merged)
        self.assertNotIn('old()', merged)
        self.assertEqual(merged.count('2\\InternalId='), 1)
        self.assertIn('size=2', merged.splitlines())
        self.assertEqual(toolset.merge_copyq_commands(merged, self.command), merged)

    def test_converts_single_command_section(self):
        merged = toolset.merge_copyq_commands(
            '[Command]\nCommand=touch /tmp/keep\nInternalId=local\nName=Local\n',
            self.command)
        self.assertTrue(merged.startswith('[Commands]\n'))
        self.assertIn('1\\Command=touch /tmp/keep', merged)
        self.assertIn('1\\InternalId=local', merged)
        self.assertIn('2\\InternalId=fw16_wayland_paste', merged)
        self.assertIn('size=2', merged.splitlines())

class MenuCatalogTests(unittest.TestCase):
    def test_details_for_every_choice(self):
        from installer.menu import DETAILS
        help_text = subprocess.check_output(['bash', 'install.sh', '--help'], text=True)
        for line in help_text.splitlines():
            if line.startswith('  '):
                self.assertIn(line.split()[0], DETAILS)
            elif '  (' in line:
                self.assertIn(line.split('  (')[0], DETAILS)

    def test_package_list_and_preview(self):
        directory = toolset.SOURCE / 'apt'
        packages = (directory / 'packages.txt').read_text().splitlines()
        inventory = (directory / 'manual-inventory.txt').read_text().splitlines()
        self.assertIn('htop', packages)
        self.assertLess(set(packages), set(inventory))
        self.assertEqual(len(set(packages)), len(packages))
        preview = subprocess.check_output(['bash', 'install.sh', 'workstation-toolset'], text=True)
        for choice in ('apt-packages', 'insync', 'openlogi', 'bitwarden-desktop'):
            self.assertIn(choice, preview)

    def test_hover_keeps_keyboard_selection(self):
        from installer import menu
        with patch.object(menu, 'curses') as curses, patch.object(menu, 'draw') as draw:
            curses.COLORS = 256
            curses.COLOR_PAIRS = 256
            curses.BUTTON1_CLICKED, curses.BUTTON1_DOUBLE_CLICKED = 1, 2
            curses.REPORT_MOUSE_POSITION = 4
            curses.getmouse.return_value = (0, 40, 7, 0, 4)
            screen = curses.initscr()
            screen.getmaxyx.return_value = (24, 120)
            screen.getch.side_effect = [ord('n'), curses.KEY_MOUSE, ord(' '), ord('n'), ord('i')]
            draw.return_value = (0, 0, 10, [(7, 37, 73, menu.FEATURES, 1)])
            result = menu.picker(screen, [('Tools', ['one', 'two'])], {'one':'One', 'two':'Two'}, set())
            self.assertEqual(draw.call_args_list[2].args[-1], (menu.FEATURES, 1))
            self.assertEqual(result, ['one'])

    def test_apt_check_only_simulates_missing_packages(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            commands = {
                'dpkg-query': 'if [ "$3" != htop ]; then echo installed; fi',
                'apt-get': 'echo "APT $*" >&2',
                'sudo': 'exit 1',
            }
            for name, body in commands.items():
                path = Path(tmp) / name
                path.write_text('#!/bin/sh\n' + body + '\n')
                path.chmod(0o755)
            result = subprocess.run(['bash', 'install.sh', 'apt-packages', '--check'],
                                    env=dict(os.environ, PATH=tmp + ':' + os.environ['PATH']),
                                    text=True, capture_output=True, check=True)
            self.assertIn('APT --simulate --no-remove install htop\n', result.stderr)
