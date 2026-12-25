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
