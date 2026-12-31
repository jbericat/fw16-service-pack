# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install Linux user preferences. The system installer never runs this as root."""

import argparse
import configparser
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parents[1] / 'workstation-toolset'
COPYQ_PASTE_SOURCE = SOURCE / 'copyq/wayland-paste.ini'
COPYQ_PREVIEW_SOURCE = SOURCE / 'copyq/preview-default.ini'
COPYQ_HIGHLIGHT_SOURCE = SOURCE / 'copyq/highlight-code.js'
COPYQ_ITEMS_SOURCE = SOURCE / 'copyq/items.css'
COPYQ_COMMAND_PREFIX = re.compile(r'^(\d+)\\([^=]+)=(.*)$')
MOUSEPAD_SCHEME_ID = 'fw16-whitesur-dark'
MOUSEPAD_DESKTOP = 'org.xfce.mousepad.desktop'
MOUSEPAD_THEME_SOURCE = SOURCE / 'mousepad/fw16-whitesur-dark.xml'
MOUSEPAD_PREFERENCES_SOURCE = SOURCE / 'mousepad/preferences.ini'
SHELL_FILES = {
    'bash': ['bashrc', 'aliases.bash', 'functions.bash'],
    'starship': ['init.bash', 'LICENSE-ISC', 'starship.toml', 'themes/multicolor.toml', 'themes/previous.toml'],
}
APPS = {'bash-customs': 'bash', 'starship': 'starship', 'ghostty-style': 'ghostty',
        'copyq': 'copyq', 'copyq-settings': 'copyq',
        'flameshot': 'flameshot', 'flameshot-settings': 'flameshot',
        'mousepad-settings': 'mousepad'}
AUTOSTART = {'copyq': 'copyq.desktop', 'flameshot': 'flameshot.desktop'}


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


def copyq_command(source, internal_id):
    config = configparser.RawConfigParser()
    config.optionxform = str
    with source.open() as stream:
        config.read_file(stream)
    command = dict(config['Command'])
    if (set(command) != {'Command', 'InternalId', 'IsScript', 'Name'}
            or command.get('InternalId') != internal_id
            or command.get('IsScript') != 'true'):
        raise ValueError(f'Unexpected CopyQ command preset: {source.name}.')
    return command


def copyq_paste_command():
    return copyq_command(COPYQ_PASTE_SOURCE, 'fw16_wayland_paste')


def copyq_preview_command():
    return copyq_command(COPYQ_PREVIEW_SOURCE, 'fw16_preview_default')


def copyq_highlight_command():
    script = COPYQ_HIGHLIGHT_SOURCE.read_text().rstrip() + '\n'
    return {
        'Command': 'copyq:\n' + script,
        'Display': 'true',
        'InternalId': 'fw16_highlight_code',
        'Name': 'Highlight Code',
    }


def quote_settings(value):
    if (value and value == value.strip()
            and not any(char in value for char in ';#"\\\n\t=')):
        return value
    escaped = (value.replace('\\', '\\\\').replace('"', '\\"')
               .replace('\n', '\\n').replace('\t', '\\t'))
    return f'"{escaped}"'


def unquote_settings(value):
    value = value.strip()
    if len(value) < 2 or value[0] != '"' or value[-1] != '"':
        return value
    result = []
    escaped = False
    for char in value[1:-1]:
        if escaped:
            result.append({'n': '\n', 't': '\t', 'r': '\r'}.get(char, char))
            escaped = False
        elif char == '\\':
            escaped = True
        else:
            result.append(char)
    if escaped:
        result.append('\\')
    return ''.join(result)


def section_bounds(lines, name):
    header = f'[{name}]'
    start = next((i for i, line in enumerate(lines) if line.strip() == header), None)
    if start is None:
        return None, None
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip().startswith('[') and lines[i].strip().endswith(']')),
               len(lines))
    return start, end


def command_block(index, command):
    return [f'{index}\\{key}={quote_settings(command[key])}' for key in sorted(command)]


def set_command_size(lines):
    start, end = section_bounds(lines, 'Commands')
    max_index = 0
    size_line = None
    last_content = start
    for number in range(start + 1, end):
        match = COPYQ_COMMAND_PREFIX.match(lines[number])
        if match:
            max_index = max(max_index, int(match.group(1)))
        if lines[number].strip():
            last_content = number
            if lines[number].strip().startswith('size='):
                size_line = number
    if not max_index:
        return
    if size_line is not None:
        lines[size_line] = f'size={max_index}'
    else:
        lines.insert(last_content + 1, f'size={max_index}')


def merge_copyq_commands(text, command):
    # Preserve local CopyQ commands; only replace or append our managed script entry.
    original = text
    lines = text.splitlines()
    changed = False
    singleton_start, singleton_end = section_bounds(lines, 'Command')
    commands_start, commands_end = section_bounds(lines, 'Commands')
    if singleton_start is not None:
        if commands_start is not None:
            raise ValueError('CopyQ commands file contains both [Command] and [Commands] sections.')
        lines[singleton_start] = '[Commands]'
        for number in range(singleton_start + 1, singleton_end):
            stripped = lines[number].lstrip()
            if stripped and not stripped.startswith(('#', ';')) and '=' in lines[number]:
                lines[number] = f'1\\{stripped}'
        commands_start, commands_end = singleton_start, singleton_end
        changed = True
    if commands_start is None:
        if lines and lines[-1].strip():
            lines.append('')
        lines.append('[Commands]')
        commands_start, commands_end = len(lines) - 1, len(lines)
        changed = True

    entries = {}
    for number in range(commands_start + 1, commands_end):
        match = COPYQ_COMMAND_PREFIX.match(lines[number])
        if match:
            entries.setdefault(int(match.group(1)), []).append(
                (number, match.group(2), match.group(3)))

    managed_id = command['InternalId']
    managed = sorted(index for index, values in entries.items()
                     if any(key == 'InternalId' and unquote_settings(raw) == managed_id
                            for _, key, raw in values))
    if len(managed) > 1:
        raise ValueError(f'Multiple CopyQ commands use InternalId {managed_id}. Remove extras first.')

    if managed:
        index = managed[0]
        current = {key: unquote_settings(raw) for _, key, raw in entries[index]}
        if current == command and not changed:
            return original
        if current != command:
            block = command_block(index, command)
            first = min(number for number, _, _ in entries[index])
            updated = []
            inserted = False
            for number, line in enumerate(lines):
                match = COPYQ_COMMAND_PREFIX.match(line)
                if commands_start < number < commands_end and match and int(match.group(1)) == index:
                    if not inserted:
                        updated.extend(block)
                        inserted = True
                    continue
                updated.append(line)
            lines = updated
            changed = True
    else:
        index = max(entries, default=0) + 1
        commands_start, commands_end = section_bounds(lines, 'Commands')
        size_line = next((i for i in range(commands_start + 1, commands_end)
                          if lines[i].strip().startswith('size=')), None)
        if size_line is not None:
            insert_at = size_line
        else:
            insert_at = commands_end
            while insert_at > commands_start + 1 and not lines[insert_at - 1].strip():
                insert_at -= 1
        lines[insert_at:insert_at] = command_block(index, command)
        changed = True

    if not changed:
        return original
    set_command_size(lines)
    return '\n'.join(lines) + '\n'


def mousepad_preferences():
    config = configparser.RawConfigParser()
    config.optionxform = str
    with MOUSEPAD_PREFERENCES_SOURCE.open() as stream:
        config.read_file(stream)
    return {section: dict(config[section]) for section in config.sections()}


def mousepad_setting_changes():
    changes = []
    for schema, values in mousepad_preferences().items():
        for key, desired in values.items():
            result = subprocess.run(['gsettings', 'get', schema, key],
                                    text=True, capture_output=True)
            if result.returncode:
                raise ValueError(f'Cannot read Mousepad setting {schema} {key}.')
            if result.stdout.strip() != desired.strip():
                changes.append((schema, key, desired))
    result = subprocess.run(['xdg-mime', 'query', 'default', 'text/plain'],
                            text=True, capture_output=True)
    if result.returncode:
        raise ValueError('Cannot query the default text/plain application.')
    if result.stdout.strip() != MOUSEPAD_DESKTOP:
        changes.append(('mime', 'text/plain', MOUSEPAD_DESKTOP))
    return changes


def apply_mousepad_settings():
    for schema, key, desired in mousepad_setting_changes():
        if schema == 'mime':
            subprocess.run(['xdg-mime', 'default', desired, key], check=True)
        else:
            subprocess.run(['gsettings', 'set', schema, key, desired], check=True)
    if mousepad_setting_changes():
        raise ValueError('Failed to apply all Mousepad settings.')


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


def plan(features, home, config, data=None):
    if data is None:
        data = home / '.local/share'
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
        if app == 'mousepad':
            for command in ('gsettings', 'xdg-mime'):
                if not shutil.which(command):
                    raise ValueError(f'Install {command} before selecting {feature}.')
            update(data / 'gtksourceview-4/styles/fw16-whitesur-dark.xml',
                   MOUSEPAD_THEME_SOURCE.read_text())
            continue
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
        elif app in AUTOSTART:
            update(config / 'autostart' / AUTOSTART[app], (SOURCE / app / AUTOSTART[app]).read_text())
            if feature == app:
                continue
            filename = 'copyq.conf' if app == 'copyq' else 'flameshot.ini'
            path = config / app / filename
            update(path, merge_ini(read(path), SOURCE / app / 'preferences.ini'))
            commands_path = theme_path = None
            if app == 'copyq':
                if not shutil.which('ydotool'):
                    raise ValueError('Install ydotool before selecting copyq-settings.')
                commands_path = config / 'copyq' / 'copyq-commands.ini'
                commands = read(commands_path)
                for command in (copyq_paste_command(), copyq_preview_command(), copyq_highlight_command()):
                    commands = merge_copyq_commands(commands, command)
                update(commands_path, commands)
                theme_path = config / 'copyq' / 'themes' / 'fw16-items.css'
                update(theme_path, COPYQ_ITEMS_SOURCE.read_text())
            if (path in changes
                    or (commands_path is not None and commands_path in changes)
                    or (theme_path is not None and theme_path in changes)):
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
    data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
    state = Path(os.environ.get('XDG_STATE_HOME') or home / '.local/state')
    if not config.is_absolute() or not data.is_absolute() or not state.is_absolute():
        parser.error('XDG configuration, data and state paths must be absolute.')
    changes = plan(args.features, home, config, data)
    if args.action == 'check':
        print(f'Linux toolset: {len(changes)} file(s) to update.')
        if 'mousepad-settings' in args.features:
            print(f'Mousepad: {len(mousepad_setting_changes())} setting(s) to update.')
    else:
        write_changes(changes, state / 'fw16-service-pack')
        if 'mousepad-settings' in args.features:
            apply_mousepad_settings()


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, configparser.Error, subprocess.SubprocessError) as error:
        sys.exit(f'Linux toolset: {error}')
