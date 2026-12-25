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
        kube = tomllib.loads(prompt.read_text())['kubernetes']
        self.assertIn('$context', kube['format'])
        self.assertIn('$namespace', kube['format'])
        self.assertFalse((self.config / 'starship.toml').exists())

    def test_independent_desktop_preferences(self):
        before = {
            'ghostty/config.ghostty': 'keybind = alt+t=new_tab\n',
            'copyq/copyq.conf': '[Options]\nmaxitems=123\n[Plugins]\nkey=local\n[Tabs]\nvalue=local\n',
            'flameshot/flameshot.ini': '[General]\nsavePath=/my/screens\n[Shortcuts]\nOTHER=Alt+A\n',
        }
        for name, text in before.items():
            path = self.config / name
            path.parent.mkdir(parents=True)
            path.write_text(text)
        features = ('copyq-settings', 'flameshot-settings', 'ghostty-style')
        changes = self.plan(*features)
        self.assertEqual(len(changes), 3)
        toolset.write_changes(changes, self.state)
        self.assertFalse(self.plan(*features))
        for name, text in before.items():
            for line in text.splitlines():
                self.assertIn(line, (self.config / name).read_text().splitlines())
        self.assertNotIn('TAKE_SCREENSHOT', (self.config / 'flameshot/flameshot.ini').read_text())
        self.assertFalse((self.home / '.bashrc').exists())

    def test_running_app_and_symlink_refused(self):
        with patch.object(toolset.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0)):
            with self.assertRaisesRegex(ValueError, 'Quit copyq'):
                toolset.plan(['copyq-settings'], self.home, self.config)
        (self.home / '.bashrc').symlink_to('managed-by-dotfiles')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.plan('bash-customs')
        self.assertFalse(self.config.exists())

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
                'apt-get': 'echo "APT $*"',
                'sudo': 'exit 1',
            }
            for name, body in commands.items():
                path = Path(tmp) / name
                path.write_text('#!/bin/sh\n' + body + '\n')
                path.chmod(0o755)
            script = Path('install.sh').read_text()
            # Bypass laptop detection for this package-manager simulation only.
            start = script.index('[[ $EUID')
            end = script.index('system_failed=false', start)
            script = script[:start] + script[end:]
            test_script = Path(tmp) / 'install.sh'
            test_script.write_text(script)
            (Path(tmp) / 'workstation-toolset').symlink_to(toolset.SOURCE)
            output = subprocess.check_output(['bash', str(test_script), 'apt-packages', '--check'],
                                             env=dict(os.environ, PATH=tmp + ':' + os.environ['PATH']), text=True)
            self.assertIn('APT --simulate --no-remove install htop\n', output)
