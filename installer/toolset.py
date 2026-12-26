# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install Linux user preferences. The system installer never runs this as root."""

import argparse
import configparser
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / 'workstation-toolset'
SHELL_FILES = {
    'bash': ['bashrc', 'aliases.bash', 'functions.bash'],
    'starship': ['init.bash', 'LICENSE-ISC', 'starship.toml', 'themes/multicolor.toml', 'themes/previous.toml'],
}
APPS = {'bash-customs': 'bash', 'starship': 'starship', 'ghostty-style': 'ghostty',
        'copyq-settings': 'copyq', 'flameshot-settings': 'flameshot'}


def merge_ini(text, preset):
    # Only parse our preset. Leave unrelated Qt data, escapes and comments intact.
    config = configparser.RawConfigParser()
    config.optionxform = str
    with preset.open() as stream:
        config.read_file(stream)
    pending = {section: dict(config[section]) for section in config.sections()}
    lines = []
    section = None

    def append_keys(values):
        lines.extend(f'{key}={value}' for key, value in values.items())

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith('[') and stripped.endswith(']'):
            append_keys(pending.pop(section, {}))
            section = stripped[1:-1]
        elif '=' in line and section in pending:
            key = line.split('=', 1)[0].strip()
            if key in pending[section]:
                line = f'{key}={pending[section].pop(key)}'
        lines.append(line)
    append_keys(pending.pop(section, {}))
    for section, values in pending.items():
        lines.append(f'[{section}]')
        append_keys(values)
    return '\n'.join(lines) + '\n'


def managed_block(text, name, content):
    start, end = f'# BEGIN FW16 {name}', f'# END FW16 {name}'
    block = f'{start}\n{content.rstrip()}\n{end}\n'
    if start not in text and end not in text:
        return text + ('\n' if text and not text.endswith('\n') else '') + block
    lines = text.splitlines(keepends=True)
    markers = [i for i, line in enumerate(lines) if line.strip() in (start, end)]
    if len(markers) != 2 or lines[markers[0]].strip() != start or lines[markers[1]].strip() != end:
        raise ValueError(f'Check existing FW16 {name} markers.')
    return ''.join(lines[:markers[0]]) + block + ''.join(lines[markers[1]+1:])


def plan(features, home, config):
    changes = {}

    def read(path):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f'Cannot manage symlink or non-file: {path}')
        return path.read_text() if path.exists() else ''

    def update(path, text):
        if read(path) != text:
            changes[path] = text

    shell = config / 'fw16-service-pack/shell'
    rc = home / '.bashrc'
    for feature in features:
        app = APPS[feature]
        if not shutil.which(app):
            raise ValueError(f'Install {app} before selecting {feature}.')
        if app in ('bash', 'starship'):
            source = SOURCE / 'shell' / app
            for name in SHELL_FILES[app]:
                update(shell / app / name, (source / name).read_text())
            entry = 'bash/bashrc' if app == 'bash' else 'starship/init.bash'
            script = '"${XDG_CONFIG_HOME:-$HOME/.config}/fw16-service-pack/shell/' + entry + '"'
            hook = f'if [[ -r {script} ]]; then source {script}; fi'
            current = changes[rc] if rc in changes else read(rc)
            update(rc, managed_block(current, feature, hook))
        elif app == 'ghostty':
            path = config / 'ghostty/config.ghostty'
            if not path.exists() and (path.parent / 'config').exists():
                raise ValueError('Migrate the legacy Ghostty config to config.ghostty first.')
            style = (SOURCE / 'ghostty/appearance.conf').read_text()
            update(path, managed_block(read(path), feature, style))
        else:
            filename = 'copyq.conf' if app == 'copyq' else 'flameshot.ini'
            path = config / app / filename
            update(path, merge_ini(read(path), SOURCE / app / 'preferences.ini'))
            if path in changes:
                status = subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', app],
                                        stdout=subprocess.DEVNULL).returncode
                if status != 1:
                    raise ValueError(f'Quit {app} completely, including its tray process, then retry.')
    return changes


def write_changes(changes, state):
    backup = None
    for path, text in changes.items():
        mode = 0o600
        if path.exists():
            if backup is None:
                state.mkdir(mode=0o700, parents=True, exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix='toolset-', dir=state))
                print(f'Previous settings: {backup}')
            shutil.copy2(path, backup / path.name)
            mode = stat.S_IMODE(path.stat().st_mode)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as tmp:
            temp = Path(tmp.name)
            try:
                tmp.write(text)
                tmp.flush()
                os.fchmod(tmp.fileno(), mode)
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)
        print(f'Updated {path}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['check', 'install'])
    parser.add_argument('features', nargs='+', choices=APPS)
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('Run as your desktop user.')
    home = Path.home()
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    state = Path(os.environ.get('XDG_STATE_HOME') or home / '.local/state')
    if not config.is_absolute() or not state.is_absolute():
        parser.error('XDG configuration and state paths must be absolute.')
    changes = plan(args.features, home, config)
    if args.action == 'check':
        print(f'Linux toolset: {len(changes)} file(s) to update.')
    else:
        write_changes(changes, state / 'fw16-service-pack')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, configparser.Error) as error:
        sys.exit(f'Linux toolset: {error}')
