# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install and restore the pinned WhiteSur-Dark GNOME theme baseline."""

import configparser
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

from . import packages
from .toolset import merge_ini

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'fw16-macos-desktop/theme'
PREFERENCES = SOURCE / 'preferences.ini'
GTK4_SETTINGS = SOURCE / 'gtk-4.0-settings.ini'
ICON_OVERLAY = SOURCE / 'overlay/icons'
GTK3_OVERLAY = SOURCE / 'overlay/gtk-3.0/gtk.css'
GTK3_USER_CSS = SOURCE / 'overlay/gtk-3.0/user.css'
GTK3_CSS_BLOCK = 'gtk3-decorations'
GTK3_THEME_FILES = ('gtk.css', 'gtk-dark.css')
USER_THEME = 'user-theme@gnome-shell-extensions.gcampax.github.com'
GTK_THEME = 'WhiteSur-Dark'
ICON_THEME = 'WhiteSur-dark'
THEME_DIRS = ('WhiteSur-Dark', 'WhiteSur-Dark-hdpi', 'WhiteSur-Dark-xhdpi')
ICON_DIRS = ('WhiteSur', 'WhiteSur-dark', 'WhiteSur-light')
GTK4_LINKS = ('assets', 'gtk.css', 'gtk-dark.css', 'windows-assets')
DOWNLOADS = {
    'gtk': packages.WHITESUR_GTK,
    'icons': packages.WHITESUR_ICONS,
}
FALLBACK_SETTINGS = {
    ('org.gnome.desktop.interface', 'gtk-theme'): "'Yaru-blue-dark'",
    ('org.gnome.desktop.interface', 'icon-theme'): "'Yaru-blue-dark'",
    ('org.gnome.desktop.interface', 'color-scheme'): "'prefer-dark'",
    ('org.gnome.desktop.interface', 'accent-color'): "'blue'",
    ('org.gnome.shell.extensions.user-theme', 'name'): "''",
}
BUILD_COMMANDS = ('sassc', 'glib-compile-resources', 'xmllint', 'gtk-update-icon-cache')


def _paths():
    home = Path.home()
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
    state = Path(os.environ.get('XDG_STATE_HOME') or home / '.local/state')
    if not (config.is_absolute() and data.is_absolute() and state.is_absolute()):
        raise ValueError('XDG configuration, data and state paths must be absolute.')
    return {
        'state_dir': state / 'fw16-service-pack',
        'state_file': state / 'fw16-service-pack/theme-state.json',
        'themes': home / '.themes',
        'icons': data / 'icons',
        'gtk3': config / 'gtk-3.0',
        'gtk4': config / 'gtk-4.0',
    }


def _overlay_digest():
    digest = hashlib.sha256()
    for label, path in (('gtk3', GTK3_OVERLAY), ('user', GTK3_USER_CSS)):
        if not path.is_file():
            raise ValueError(f'Missing theme overlay file: {path}')
        digest.update(label.encode() + b'\0' + path.read_bytes() + b'\0')
    icon_digest = tree_digest(ICON_OVERLAY)
    if icon_digest is None:
        raise ValueError(f'Missing theme icon overlay: {ICON_OVERLAY}')
    digest.update(b'icons\0' + icon_digest.encode() + b'\0')
    return digest.hexdigest()


def _pins():
    return {
        'gtk': packages.WHITESUR_GTK[1],
        'icons': packages.WHITESUR_ICONS[1],
        'options': 'gtk:-c dark -o normal; icons:default',
        'overlay': _overlay_digest(),
    }


def _desired_settings():
    config = configparser.RawConfigParser()
    config.optionxform = str
    with PREFERENCES.open() as stream:
        config.read_file(stream)
    settings = []
    for section in config.sections():
        schema = 'org.gnome.' + section.replace('/', '.')
        for key, value in config.items(section):
            settings.append((schema, key, value.strip()))
    if not settings:
        raise ValueError('WhiteSur theme preferences snapshot is empty.')
    return settings


def tree_digest(root):
    if root.is_symlink() or not root.is_dir():
        return None
    digest = hashlib.sha256()
    entries = sorted(root.rglob('*'), key=lambda path: str(path.relative_to(root)))
    for path in entries:
        relative = str(path.relative_to(root))
        if path.is_symlink():
            target = os.path.normpath(os.readlink(path))
            digest.update(b'L\0' + relative.encode() + b'\0' + target.encode() + b'\0')
        elif path.is_dir():
            digest.update(b'D\0' + relative.encode() + b'\0')
        elif path.is_file():
            digest.update(b'F\0' + relative.encode() + b'\0')
            with path.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(chunk)
            digest.update(b'\0')
    return digest.hexdigest()


def _download(name, directory):
    url, expected = DOWNLOADS[name]
    archive = directory / f'whitesur-{name}.tar.gz'
    print(f'Downloading {url}', flush=True)
    with urllib.request.urlopen(url, timeout=120) as response, archive.open('xb') as destination:
        shutil.copyfileobj(response, destination)
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError(f'WhiteSur {name} source archive SHA-256 mismatch. Refusing build.')
    return archive


def _extract(archive, directory):
    directory.mkdir()
    try:
        with tarfile.open(archive) as tarball:
            tarball.extractall(directory, filter='data')
    except (tarfile.TarError, OSError) as error:
        raise ValueError(f'Could not unpack {archive.name}: {error}') from error
    roots = [path for path in directory.iterdir() if path.is_dir() and not path.is_symlink()]
    if len(roots) != 1:
        raise ValueError(f'Unexpected source archive layout in {archive.name}.')
    return roots[0]


def _run_upstream(command, source, home, label):
    environment = dict(os.environ, HOME=str(home))
    result = subprocess.run(command, cwd=source, env=environment, text=True,
                            capture_output=True, stdin=subprocess.DEVNULL)
    if result.returncode:
        output = (result.stderr or result.stdout).strip().splitlines()[-6:]
        raise ValueError(f'{label} failed: ' + (' | '.join(output) or f'exit {result.returncode}'))


def build_assets(directory):
    missing = [command for command in BUILD_COMMANDS if not shutil.which(command)]
    if missing:
        raise ValueError('Missing theme build commands: ' + ', '.join(missing))
    gtk_archive = _download('gtk', directory)
    icon_archive = _download('icons', directory)
    gtk_source = _extract(gtk_archive, directory / 'gtk-source')
    icon_source = _extract(icon_archive, directory / 'icon-source')
    staging_home = directory / 'home'
    staging_home.mkdir()
    _run_upstream(['bash', str(gtk_source / 'install.sh'), '-c', 'dark', '-o', 'normal'],
                  gtk_source, staging_home, 'WhiteSur GTK theme build')
    icon_destination = directory / 'icons'
    _run_upstream(['bash', str(icon_source / 'install.sh'), '-d', str(icon_destination)],
                  icon_source, staging_home, 'WhiteSur icon theme build')
    themes, icons = {}, {}
    for name in THEME_DIRS:
        path = staging_home / '.themes' / name
        if path.is_symlink() or not path.is_dir():
            raise ValueError(f'WhiteSur GTK build did not produce {name}.')
        themes[name] = path
    for name in ICON_DIRS:
        path = icon_destination / name
        if path.is_symlink() or not path.is_dir():
            raise ValueError(f'WhiteSur icon build did not produce {name}.')
        icons[name] = path
    return {'themes': themes, 'icons': icons}


def _staged_digests(staged):
    digests = {}
    for kind, names in (('themes', THEME_DIRS), ('icons', ICON_DIRS)):
        for name in names:
            digest = tree_digest(staged[kind][name])
            if digest is None:
                raise ValueError(f'WhiteSur {kind} build is missing {name}.')
            digests[f'{kind}:{name}'] = digest
    return digests


def _apply_icon_overlay(staged):
    if not ICON_OVERLAY.is_dir():
        raise ValueError(f'Missing theme icon overlay: {ICON_OVERLAY}')
    overlays = sorted(path for path in ICON_OVERLAY.rglob('*') if path.is_file())
    if not overlays:
        raise ValueError(f'Theme icon overlay is empty: {ICON_OVERLAY}')
    for source in overlays:
        relative = source.relative_to(ICON_OVERLAY)
        for name in ICON_DIRS:
            root = staged['icons'][name]
            target = root / relative
            if not target.parent.exists():
                continue
            if target.is_symlink() or target.exists():
                if target.is_dir() and not target.is_symlink():
                    raise ValueError(f'Icon overlay target is a directory: {target}')
                target.unlink()
            shutil.copyfile(source, target)
            target.chmod(0o644)
    for name in ICON_DIRS:
        root = staged['icons'][name]
        if (root / 'index.theme').is_file():
            subprocess.run(
                ['gtk-update-icon-cache', '-f', '-t', '-q', str(root)],
                check=True,
            )


def _apply_gtk3_overlay(staged):
    if not GTK3_OVERLAY.is_file():
        raise ValueError(f'Missing theme GTK3 overlay: {GTK3_OVERLAY}')
    overlay = GTK3_OVERLAY.read_text().rstrip('\n') + '\n'
    if not overlay.strip():
        raise ValueError(f'Theme GTK3 overlay is empty: {GTK3_OVERLAY}')
    applied = 0
    for name in THEME_DIRS:
        gtk3 = staged['themes'][name] / 'gtk-3.0'
        if not gtk3.exists() and not gtk3.is_symlink():
            continue
        if gtk3.is_symlink() or not gtk3.is_dir():
            raise ValueError(f'Unexpected GTK3 theme directory: {gtk3}')
        for filename in GTK3_THEME_FILES:
            path = gtk3 / filename
            if not path.exists() and not path.is_symlink():
                continue
            if path.is_symlink() or not path.is_file():
                raise ValueError(f'Unexpected GTK3 theme file: {path}')
            text = path.read_text()
            separator = '\n' if text and not text.endswith('\n') else ''
            path.write_text(text + separator + overlay)
            applied += 1
    if not applied:
        raise ValueError('WhiteSur GTK3 theme CSS is missing from the build.')


def _load_state(path):
    if not path.exists() and not path.is_symlink():
        return None
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Cannot manage theme state at {path}.')
    try:
        state = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f'Could not read theme state at {path}: {error}') from error
    if not isinstance(state, dict):
        raise ValueError(f'Unexpected theme state at {path}.')
    return state


def _save_state(path, state):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as temporary:
        temp = Path(temporary.name)
        try:
            os.fchmod(temporary.fileno(), 0o600)
            json.dump(state, temporary, indent=2, sort_keys=True)
            temporary.write('\n')
            temporary.flush()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def _mark(state, path):
    key = str(path)
    managed = state.setdefault('managed', [])
    if key not in managed:
        managed.append(key)


def _mark_setting(state, key):
    managed = state.setdefault('managed_settings', [])
    if key not in managed:
        managed.append(key)


def _remove_path(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _backup(layout, state, path):
    key = str(path)
    backups = state.setdefault('backups', {})
    if key in backups:
        return
    if 'backup_dir' not in state:
        layout['state_dir'].mkdir(mode=0o700, parents=True, exist_ok=True)
        state['backup_dir'] = tempfile.mkdtemp(prefix='theme-backup-', dir=layout['state_dir'])
    backup_dir = Path(state['backup_dir'])
    destination = backup_dir / f'{len(backups)}-{path.name}'
    if path.is_symlink():
        os.symlink(os.readlink(path), destination)
        path.unlink()
    elif path.exists():
        shutil.move(str(path), str(destination))
    else:
        return
    backups[key] = str(destination)


def _prepare_target(layout, state, path):
    key = str(path)
    if not path.exists() and not path.is_symlink():
        return
    if key in state.get('backups', {}) or key in state.get('managed', []):
        _remove_path(path)
    else:
        _backup(layout, state, path)


def _install_trees(layout, state, staged, digests):
    for kind, names in (('themes', THEME_DIRS), ('icons', ICON_DIRS)):
        destination_root = layout['themes'] if kind == 'themes' else layout['icons']
        for name in names:
            target = destination_root / name
            if tree_digest(target) == digests[f'{kind}:{name}']:
                _mark(state, target)
                continue
            destination_root.mkdir(mode=0o755, parents=True, exist_ok=True)
            _prepare_target(layout, state, target)
            temporary = destination_root / f'.{name}.fw16-theme-tmp'
            if temporary.exists() or temporary.is_symlink():
                _remove_path(temporary)
            try:
                shutil.copytree(staged[kind][name], temporary, symlinks=True)
                os.replace(temporary, target)
            except BaseException:
                if temporary.exists() or temporary.is_symlink():
                    _remove_path(temporary)
                raise
            _mark(state, target)


def _ensure_directory(path):
    if path.is_symlink() or (path.exists() and not path.is_dir()):
        raise ValueError(f'Cannot manage theme path {path}.')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)


def _write_text(path, text, mode):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as temporary:
        temp = Path(temporary.name)
        try:
            temporary.write(text)
            temporary.flush()
            os.fchmod(temporary.fileno(), mode)
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def _managed_css(text, name, content):
    start, end = f'/* BEGIN FW16 {name} */', f'/* END FW16 {name} */'
    block = f'{start}\n{content.rstrip()}\n{end}\n'
    if start not in text and end not in text:
        return text + ('\n' if text and not text.endswith('\n') else '') + block
    lines = text.splitlines(keepends=True)
    markers = [i for i, line in enumerate(lines) if line.strip() in (start, end)]
    if len(markers) != 2 or lines[markers[0]].strip() != start or lines[markers[1]].strip() != end:
        raise ValueError(f'Check existing FW16 {name} markers.')
    return ''.join(lines[:markers[0]]) + block + ''.join(lines[markers[1]+1:])


def _ensure_gtk3(layout, state):
    gtk3 = layout['gtk3']
    _ensure_directory(gtk3)
    path = gtk3 / 'gtk.css'
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f'Cannot manage symlink or non-file: {path}')
    current = path.read_text() if path.exists() else ''
    updated = _managed_css(current, GTK3_CSS_BLOCK, GTK3_USER_CSS.read_text())
    if updated == current:
        return
    if path.exists():
        _prepare_target(layout, state, path)
    _write_text(path, updated, 0o644)
    _mark(state, path)


def _ensure_gtk4(layout, state):
    gtk4 = layout['gtk4']
    _ensure_directory(gtk4)
    source_dir = layout['themes'] / GTK_THEME / 'gtk-4.0'
    for name in GTK4_LINKS:
        source = source_dir / name
        if not source.exists() and not source.is_symlink():
            raise ValueError(f'Missing built GTK4 theme file: {source}')
        link = gtk4 / name
        if link.is_symlink() and link.resolve(strict=False) == source.resolve(strict=False):
            _mark(state, link)
            continue
        _prepare_target(layout, state, link)
        os.symlink(str(source), str(link))
        _mark(state, link)


def _ensure_gtk4_settings(layout, state):
    gtk4 = layout['gtk4']
    _ensure_directory(gtk4)
    path = gtk4 / 'settings.ini'
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f'Cannot manage symlink or non-file: {path}')
    current = path.read_text() if path.exists() else ''
    updated = merge_ini(current, GTK4_SETTINGS)
    if updated == current:
        return
    if path.exists():
        _prepare_target(layout, state, path)
    _write_text(path, updated, 0o644)
    _mark(state, path)


def _gsettings_get(schema, key):
    result = subprocess.run(['gsettings', 'get', schema, key], text=True, capture_output=True)
    if result.returncode:
        message = result.stderr.strip() or result.stdout.strip()
        raise ValueError(f'Cannot read GNOME setting {schema} {key}: {message}')
    return result.stdout.strip()


def _gsettings_set(schema, key, value):
    result = subprocess.run(['gsettings', 'set', schema, key, value], text=True, capture_output=True)
    if result.returncode:
        message = result.stderr.strip() or result.stdout.strip()
        raise ValueError(f'Cannot set GNOME setting {schema} {key}: {message}')


def _apply_settings(state, desired):
    backups = state.setdefault('settings', {})
    for schema, key, value in desired:
        identifier = f'{schema} {key}'
        current = _gsettings_get(schema, key)
        if current == value:
            continue
        if identifier not in backups and identifier not in state.get('managed_settings', []):
            backups[identifier] = current
        _gsettings_set(schema, key, value)
        _mark_setting(state, identifier)


def _trees_match_state(layout, state, pins):
    if not state or state.get('pins') != pins:
        return False
    trees = state.get('trees') or {}
    for kind, names in (('themes', THEME_DIRS), ('icons', ICON_DIRS)):
        root = layout['themes'] if kind == 'themes' else layout['icons']
        for name in names:
            expected = trees.get(f'{kind}:{name}')
            if expected is None or tree_digest(root / name) != expected:
                return False
    return True


def _gtk3_current(layout):
    path = layout['gtk3'] / 'gtk.css'
    if path.is_symlink() or not path.is_file():
        return False
    current = path.read_text()
    return _managed_css(current, GTK3_CSS_BLOCK, GTK3_USER_CSS.read_text()) == current


def _gtk4_current(layout):
    source_dir = layout['themes'] / GTK_THEME / 'gtk-4.0'
    for name in GTK4_LINKS:
        link = layout['gtk4'] / name
        source = source_dir / name
        if not link.is_symlink() or link.resolve(strict=False) != source.resolve(strict=False):
            return False
    settings = layout['gtk4'] / 'settings.ini'
    if settings.is_symlink() or not settings.is_file():
        return False
    current = settings.read_text()
    return merge_ini(current, GTK4_SETTINGS) == current


def _current(layout, desired, pins, state):
    if not _trees_match_state(layout, state, pins):
        return False
    if not _gtk3_current(layout):
        return False
    if not _gtk4_current(layout):
        return False
    return all(_gsettings_get(schema, key) == value for schema, key, value in desired)


def install(apply):
    layout = _paths()
    desired = _desired_settings()
    pins = _pins()
    state = _load_state(layout['state_file'])
    if not apply:
        if _current(layout, desired, pins, state):
            print(f'{GTK_THEME} theme already installed.')
        else:
            print(f'Would download and install {GTK_THEME} theme and {ICON_THEME} icons from pinned sources.')
        return
    if _current(layout, desired, pins, state):
        print(f'{GTK_THEME} theme already installed.')
        return
    if state is None:
        state = {'version': 1}
    state['version'] = 1
    trees_match = _trees_match_state(layout, state, pins)
    state['pins'] = pins
    if trees_match:
        digests = state.get('trees', {})
    else:
        with tempfile.TemporaryDirectory(prefix='fw16-white-theme-') as tmp:
            staged = build_assets(Path(tmp))
            _apply_icon_overlay(staged)
            _apply_gtk3_overlay(staged)
            digests = _staged_digests(staged)
            _install_trees(layout, state, staged, digests)
        state['trees'] = digests
    _ensure_gtk3(layout, state)
    _ensure_gtk4(layout, state)
    _ensure_gtk4_settings(layout, state)
    _apply_settings(state, desired)
    _save_state(layout['state_file'], state)
    print(f'Installed {GTK_THEME} theme and {ICON_THEME} icons.')


def uninstall():
    layout = _paths()
    state = _load_state(layout['state_file'])
    if state is None:
        raise ValueError('No managed WhiteSur theme state found.')
    desired = _desired_settings()
    backups = state.get('backups', {})
    for value in sorted(state.get('managed', []), key=len, reverse=True):
        path = Path(value)
        if path.exists() or path.is_symlink():
            _remove_path(path)
    for original, backup in backups.items():
        path = Path(original)
        source = Path(backup)
        if source.exists() or source.is_symlink():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(path))
    recorded = state.get('settings', {})
    for schema, key, _ in desired:
        identifier = f'{schema} {key}'
        restore = recorded.get(identifier, FALLBACK_SETTINGS.get((schema, key)))
        if restore is None:
            continue
        try:
            current = _gsettings_get(schema, key)
        except ValueError:
            continue
        if current != restore:
            _gsettings_set(schema, key, restore)
    backup_dir = state.get('backup_dir')
    if backup_dir:
        path = Path(backup_dir)
        if path.exists():
            shutil.rmtree(path)
    layout['state_file'].unlink(missing_ok=True)
    try:
        layout['state_dir'].rmdir()
    except OSError:
        pass
    print('Restored the previous GNOME theme and removed WhiteSur theme files.')


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='Install or remove the WhiteSur-Dark GNOME theme baseline.')
    parser.add_argument('action', choices=['install', 'check', 'uninstall'])
    args = parser.parse_args(argv)
    if os.geteuid() == 0:
        parser.error('Run as your desktop user.')
    try:
        if args.action == 'uninstall':
            uninstall()
        else:
            install(args.action == 'install')
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(f'WhiteSur theme: {error}')


if __name__ == '__main__':
    main()
