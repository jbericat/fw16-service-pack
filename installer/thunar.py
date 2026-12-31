# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Apply the saved Thunar xfconf preferences."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ElementTree

from . import toolset

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'fw16-macos-desktop/thunar/preferences.xml'
PORTALS_SOURCE = ROOT / 'fw16-macos-desktop/thunar/portals.conf'
SERVICE_SOURCE = ROOT / 'fw16-macos-desktop/thunar/org.freedesktop.FileManager1.service'
CHANNEL = 'thunar'
FILE_MANAGER_ID = 'thunar.desktop'
TYPES = ('string', 'bool', 'int', 'uint')


def preferences():
    try:
        root = ElementTree.parse(SOURCE).getroot()
    except (OSError, ElementTree.ParseError) as error:
        raise ValueError(f'Could not read Thunar preferences snapshot: {error}') from error
    if root.tag != 'channel' or root.get('name') != CHANNEL:
        raise ValueError(f'Unexpected Thunar preferences snapshot: {SOURCE}')
    settings = []
    seen = set()
    for prop in root.findall('property'):
        name = prop.get('name')
        value_type = prop.get('type')
        value = prop.get('value')
        if not name or value_type not in TYPES or value is None:
            raise ValueError(f'Invalid Thunar preference entry: {name!r}')
        name = '/' + name.lstrip('/')
        if name in seen:
            raise ValueError(f'Duplicate Thunar preference: {name}')
        seen.add(name)
        settings.append((name, value_type, value))
    if not settings:
        raise ValueError(f'Thunar preferences snapshot is empty: {SOURCE}')
    return settings


def _current(name):
    result = subprocess.run(['xfconf-query', '-c', CHANNEL, '-p', name],
                            text=True, capture_output=True)
    if result.returncode:
        if 'does not exist' in result.stderr:
            return None
        message = result.stderr.strip() or result.stdout.strip() or f'exit {result.returncode}'
        raise ValueError(f'Cannot read Thunar setting {name}: {message}')
    return result.stdout.rstrip('\n')


def setting_changes():
    changes = []
    for name, value_type, value in preferences():
        current = _current(name)
        if current != value:
            changes.append((name, value_type, value))
    return changes


def apply_settings():
    changes = setting_changes()
    for name, value_type, value in changes:
        command = ['xfconf-query', '-c', CHANNEL, '-p', name]
        if _current(name) is None:
            command += ['-n', '-t', value_type]
        command += ['-s', value]
        result = subprocess.run(command, text=True, capture_output=True)
        if result.returncode:
            message = result.stderr.strip() or result.stdout.strip() or f'exit {result.returncode}'
            raise ValueError(f'Cannot set Thunar setting {name}: {message}')
    if setting_changes():
        raise ValueError('Failed to apply all Thunar settings.')
    return len(changes)


def _paths():
    home = Path.home()
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
    state = Path(os.environ.get('XDG_STATE_HOME') or home / '.local/state')
    if not (config.is_absolute() and data.is_absolute() and state.is_absolute()):
        raise ValueError('XDG configuration, data and state paths must be absolute.')
    return config, data, state


def file_changes():
    config, data, _ = _paths()
    changes = {}
    portals = config / 'xdg-desktop-portal/portals.conf'
    if portals.is_symlink() or (portals.exists() and not portals.is_file()):
        raise ValueError(f'Cannot manage symlink or non-file: {portals}')
    current = portals.read_text() if portals.exists() else ''
    updated = toolset.merge_ini(current, PORTALS_SOURCE)
    if updated != current:
        changes[portals] = updated
    service = data / 'dbus-1/services/org.freedesktop.FileManager1.service'
    if service.is_symlink() or (service.exists() and not service.is_file()):
        raise ValueError(f'Cannot manage symlink or non-file: {service}')
    current = service.read_text() if service.exists() else ''
    desired = SERVICE_SOURCE.read_text()
    if current != desired:
        changes[service] = desired
    return changes


def _mime_default():
    result = subprocess.run(['xdg-mime', 'query', 'default', 'inode/directory'],
                            text=True, capture_output=True)
    if result.returncode:
        message = result.stderr.strip() or result.stdout.strip() or f'exit {result.returncode}'
        raise ValueError(f'Cannot query the default file manager: {message}')
    return result.stdout.strip()


def default_file_manager_needed():
    return _mime_default() != FILE_MANAGER_ID


def apply_file_manager():
    config, data, state = _paths()
    changes = file_changes()
    if changes:
        toolset.write_changes(changes, state / 'fw16-service-pack')
    updated = len(changes)
    if default_file_manager_needed():
        result = subprocess.run(['xdg-mime', 'default', FILE_MANAGER_ID, 'inode/directory'],
                                text=True, capture_output=True)
        if result.returncode:
            message = result.stderr.strip() or result.stdout.strip() or f'exit {result.returncode}'
            raise ValueError(f'Cannot set Thunar as the default file manager: {message}')
        updated += 1
    if file_changes() or default_file_manager_needed():
        raise ValueError('Failed to apply Thunar file-manager defaults.')
    return updated


def main(argv=None):
    parser = argparse.ArgumentParser(description='Apply the saved Thunar preferences.')
    parser.add_argument('action', choices=['check', 'install'])
    args = parser.parse_args(argv)
    if os.geteuid() == 0:
        parser.error('Run as your logged-in desktop user.')
    try:
        changes = setting_changes()
        files = file_changes()
        mime = default_file_manager_needed()
        if args.action == 'check':
            print(f'Thunar: {len(changes)} setting(s), {len(files)} file(s) and '
                  f'{1 if mime else 0} file-manager default(s) to update.')
        else:
            updated = apply_settings()
            files_updated = apply_file_manager()
            print(f'Thunar: updated {updated} setting(s) and {files_updated} file-manager default(s).')
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f'Thunar preferences: {error}')


if __name__ == '__main__':
    main()
