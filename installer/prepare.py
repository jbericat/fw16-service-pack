# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Plan each feature separately. Only --apply may acquire dependencies or take backups."""

import ast
import configparser
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

from . import packages, system, theme, thunar, toolset

ROOT = Path(__file__).resolve().parents[1]
LIGHTS = {'idle-lighting', 'boot-lighting', 'shutdown-lighting'}
PHYSICAL = set(system.FILES) | {'idle-lighting', 'idle-dim'}
ARCMENU = 'arcmenu@arcmenu.com'
MISSION = 'mission-ws@geraldhofbauer.net'
GLOBAL_MENU = 'global-menu@unmade.space'
MONITOR_BAR = 'multi-monitors-bar@frederykabryan'
PRESET = (ARCMENU, MISSION, 'extension-list@tu.berry', 'xremap@k0kubun.com')
EXTENSIONS = {
    'arcmenu': (ARCMENU,), 'workspaces': (MISSION,), 'extensions': PRESET,
    'legacy-preferences': PRESET, 'xremap': ('xremap@k0kubun.com',),
    'vitals': ('Vitals@CoreCoding.com',), 'global-menu': (GLOBAL_MENU,),
    'multimonitor-bar': (MONITOR_BAR,),
}
ERRORS = (OSError, ValueError, subprocess.SubprocessError, configparser.Error, zipfile.BadZipFile)
LOCAL_EXTENSIONS = {
    'flameshot-pin@fw16-service-pack': (
        ROOT / 'fw16-macos-desktop/extensions/flameshot-pin@fw16-service-pack',
        ('flameshot', 'flameshot-settings', 'extensions', 'legacy-preferences'),
    ),
}


def shell_version():
    try:
        output = subprocess.check_output(['gnome-shell', '--version'], text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    parts = output.strip().split()
    if not parts or '.' not in parts[-1]:
        return None
    major, _, minor = parts[-1].partition('.')
    try:
        return int(major), int(minor or 0)
    except ValueError:
        return None


def physical_framework():
    # QEMU can advertise the laptop's exact SMBIOS values.
    try:
        virt = subprocess.run(['systemd-detect-virt'], capture_output=True, text=True)
        if virt.returncode != 1 or virt.stdout.strip() != 'none':
            return False
        dmi = Path('/sys/class/dmi/id')
        return ((dmi / 'sys_vendor').read_text().strip() == 'Framework'
                and (dmi / 'product_name').read_text().startswith('Laptop 16'))
    except OSError:
        return False


def backup_desktop():
    directory = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'fw16-service-pack'
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, prefix='gnome-', suffix='.ini', delete=False) as out:
        subprocess.run(['dconf', 'dump', '/org/gnome/'], check=True, stdout=out)
        print(f'Saved GNOME settings to {out.name}')


def extensions(*options):
    return set(subprocess.check_output(
        ['gnome-extensions', 'list', *options], text=True, timeout=5).splitlines())


class PendingDialog(TimeoutError):
    """Shell may still be showing a confirmation. Do not stack another dialog."""


def wait_for_extension(uuid, *, active=False, timeout=90):
    # The D-Bus service can exit while Shell is still displaying its dialog.
    # Poll the actual extension registry without opening duplicate dialogs.
    deadline = time.monotonic() + timeout
    while True:
        try:
            if uuid in extensions(*(['--active'] if active else [])):
                return
        except subprocess.SubprocessError:
            pass
        if time.monotonic() < deadline:
            time.sleep(1)
            continue
        if active:
            raise ValueError(f'{uuid} was not active after {timeout}s. Check GNOME Extensions.')
        if not sys.stdin.isatty():
            raise PendingDialog(f'{uuid} was not installed after {timeout}s. Check GNOME Extensions.')
        print(f'Still waiting for {uuid}. Approve in GNOME or press Enter here if you dismissed it.',
              flush=True)
        while not select.select([sys.stdin], [], [], 1)[0]:
            if uuid in extensions():
                return
        sys.stdin.readline()
        if uuid in extensions():
            return
        raise PendingDialog(f'{uuid} was not installed. Check GNOME Extensions.')


def install_extension(uuid):
    print(f'Confirm {uuid} in the GNOME desktop dialog.', flush=True)
    response = subprocess.run(
        ['gdbus', 'call', '--session', '--timeout', '120',
         '--dest', 'org.gnome.Shell.Extensions',
         '--object-path', '/org/gnome/Shell/Extensions',
         '--method', 'org.gnome.Shell.Extensions.InstallRemoteExtension', uuid],
        text=True, capture_output=True)
    if 'cancel' in response.stdout.lower():
        raise ValueError(f'Installation of {uuid} was cancelled.')
    if response.returncode and not any(msg in response.stderr for msg in ('NoReply', 'Timeout', 'timed out')):
        raise ValueError(response.stderr.strip() or f'Could not install {uuid}.')
    wait_for_extension(uuid)
    print(f'Confirmed installation of {uuid}', flush=True)


def _gsettings_list(schema, key):
    result = subprocess.run(['gsettings', 'get', schema, key], text=True,
                            capture_output=True, check=True)
    try:
        value = ast.literal_eval(result.stdout.strip())
    except (SyntaxError, ValueError) as error:
        raise ValueError(f'Unexpected {schema} {key} setting: {result.stdout.strip()}') from error
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f'Unexpected {schema} {key} setting: {result.stdout.strip()}')
    return value


def _local_extension_target(uuid):
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    if not data.is_absolute():
        raise ValueError('XDG_DATA_HOME must be absolute.')
    target = data / 'gnome-shell/extensions' / uuid
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise ValueError(f'Cannot manage local extension at {target}.')
    return target


def local_extension_current(uuid):
    source, _ = LOCAL_EXTENSIONS[uuid]
    target = _local_extension_target(uuid)
    for path in sorted(source.iterdir()):
        if not path.is_file():
            raise ValueError(f'Unexpected entry in bundled extension: {path}')
        destination = target / path.name
        if destination.is_symlink() or (destination.exists() and not destination.is_file()):
            raise ValueError(f'Cannot manage local extension file: {destination}')
        if not destination.exists() or destination.read_bytes() != path.read_bytes():
            return False
    return True


def install_local_extension(uuid):
    source, _ = LOCAL_EXTENSIONS[uuid]
    metadata = json.loads((source / 'metadata.json').read_text())
    if metadata.get('uuid') != uuid:
        raise ValueError(f'Bundled extension metadata does not match {uuid}.')
    target = _local_extension_target(uuid)
    changed = False
    for path in sorted(source.iterdir()):
        if not path.is_file():
            raise ValueError(f'Unexpected entry in bundled extension: {path}')
        destination = target / path.name
        content = path.read_bytes()
        if destination.is_symlink() or (destination.exists() and not destination.is_file()):
            raise ValueError(f'Cannot manage local extension file: {destination}')
        if destination.exists() and destination.read_bytes() == content:
            continue
        target.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='wb', dir=target, delete=False) as temporary:
            temp = Path(temporary.name)
            try:
                temporary.write(content)
                temporary.flush()
                os.fchmod(temporary.fileno(), 0o644)
                os.replace(temp, destination)
            finally:
                temp.unlink(missing_ok=True)
        changed = True
    return changed


def enable_local_extension(uuid):
    enabled = _gsettings_list('org.gnome.shell', 'enabled-extensions')
    if uuid not in enabled:
        subprocess.run(['gsettings', 'set', 'org.gnome.shell', 'enabled-extensions',
                        '[' + ', '.join(repr(item) for item in [*enabled, uuid]) + ']'], check=True)
    disabled = _gsettings_list('org.gnome.shell', 'disabled-extensions')
    if uuid in disabled:
        remaining = [item for item in disabled if item != uuid]
        subprocess.run(['gsettings', 'set', 'org.gnome.shell', 'disabled-extensions',
                        '[' + ', '.join(repr(item) for item in remaining) + ']'], check=True)


def ensure_local_extensions(features, apply, fail):
    for uuid, (_, keys) in LOCAL_EXTENSIONS.items():
        selected = sorted(set(keys) & set(features))
        if not selected:
            continue
        try:
            if not local_extension_current(uuid):
                if not apply:
                    print(f'Would install bundled GNOME extension {uuid}.')
                    continue
                if install_local_extension(uuid):
                    print(f'Installed bundled GNOME extension {uuid}. Log out and back in to load it.')
            if apply:
                enable_local_extension(uuid)
        except ERRORS as error:
            for key in selected:
                fail(key, str(error))


def screensaver_active():
    # A switched-away session can still answer GNOME Shell extension queries.
    # Older desktops without this interface use the normal extension probes.
    try:
        result = subprocess.run([
            'gdbus', 'call', '--session', '--dest', 'org.gnome.ScreenSaver',
            '--object-path', '/org/gnome/ScreenSaver',
            '--method', 'org.gnome.ScreenSaver.GetActive',
        ], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and result.stdout.strip() == '(true,)'


def ensure_extensions(features, apply, fail):
    requested = {key: EXTENSIONS[key] for key in features if key in EXTENSIONS}
    if not requested:
        return
    try:
        present = extensions()
    except ERRORS:
        for key in requested:
            fail(key, 'No active GNOME Shell session.')
        return
    pending = None
    for uuid in sorted({item for items in requested.values() for item in items} - present):
        if not any(key in features and uuid in items for key, items in requested.items()):
            continue
        if not apply:
            print(f'Would ask GNOME Shell to install {uuid}')
            continue
        try:
            if pending:
                raise ValueError(f'No new dialog opened while {pending} is unresolved.')
            install_extension(uuid)
        except ERRORS as error:
            if isinstance(error, PendingDialog):
                pending = uuid
            for key, items in requested.items():
                if uuid in items and key in features:
                    fail(key, f'{uuid} unavailable: {error}')


def has_keyboard_access():
    return os.access('/dev/uinput', os.W_OK) and any(
        os.access(event, os.R_OK) for event in keyboard_devices()[1:])


def request_access(name, description, devices):
    # A global selection is never consent to grant raw device access.
    if not sys.stdin.isatty() or os.environ.get('SSH_CONNECTION'):
        return False
    source = Path(__file__).with_name(f'71-fw16-{name}.rules')
    target = Path('/etc/udev/rules.d') / source.name
    if target.is_symlink() or target.exists():
        raise ValueError(f'Check existing device policy at {target}.')
    print(f'{name} needs a persistent device rule at {target}.')
    print(f'This lets applications in any active local session {description}.')
    if input('Allow this access? [y/N] ').strip().lower() not in ('y', 'yes'):
        return False
    subprocess.run(['sudo', 'install', '-m', '0644', source, target], check=True)
    subprocess.run(['sudo', 'udevadm', 'control', '--reload-rules'], check=True)
    for device in devices:
        subprocess.run(['sudo', 'udevadm', 'trigger', '--settle', '--action=change', device], check=True)
    return True


def keyboard_devices():
    devices = [Path('/dev/uinput')]
    for event in Path('/dev/input').glob('event*'):
        info = subprocess.run(['udevadm', 'info', '-q', 'property', event], text=True, capture_output=True)
        properties = info.stdout.splitlines()
        if 'ID_INPUT_KEYBOARD=1' in properties or 'ID_INPUT_MOUSE=1' in properties:
            devices.append(event)
    return devices


def framework_hid_devices():
    ids = {'HID_ID=0003:000032AC:00000012', 'HID_ID=0003:000032AC:00000014'}
    for path in Path('/sys/class/hidraw').glob('hidraw*/device/uevent'):
        if ids.intersection(path.read_text().upper().splitlines()):
            yield Path('/dev') / path.parent.parent.name


def check_lighting(features, apply):
    devices = {path.read_text().strip().lower() for path in Path('/sys/bus/usb/devices').glob('*/idProduct')
               if (path.parent / 'idVendor').read_text().strip().lower() == '32ac'}
    if not {'0012', '0014'} <= devices:
        raise ValueError('Framework keyboard and numpad are both required.')
    path = Path('/usr/local/bin/qmk_hid')
    if features == {'idle-lighting'} and shutil.which('qmk_hid'):
        path = Path(shutil.which('qmk_hid'))
    packages.binary('qmk_hid', path, apply)
    if path.exists():
        expected = {'32ac:0012', '32ac:0014'}
        if not expected <= set(system.output(path, '-l').lower().splitlines()):
            if not apply:
                print('Lighting: will ask separately for access to the Framework input modules.')
                return False
            if not request_access('qmk', 'control the Framework keyboard and numpad via HID',
                                  framework_hid_devices()):
                raise ValueError('Keyboard HID access was not approved.')
            if not expected <= set(system.output(path, '-l').lower().splitlines()):
                raise ValueError('Check HID access to the keyboard and numpad.')
    return path.exists()


def prepare(features, apply):
    ready = set(features)
    skipped = {}
    failed = {}

    def skip(feature, reason):
        ready.discard(feature)
        skipped.setdefault(feature, str(reason))

    def fail(feature, reason):
        ready.discard(feature)
        failed[feature] = str(reason)

    if ready & PHYSICAL and not physical_framework():
        for key in ready & PHYSICAL:
            skip(key, 'Requires a physical Framework Laptop 16.')
    shell_features = ready & (set(EXTENSIONS) | {'theme'})
    if shell_features:
        version = shell_version()
        if version is None:
            for key in shell_features:
                fail(key, 'Could not determine the GNOME Shell version.')
        elif version < (50, 0):
            reason = (f'Requires GNOME Shell 50 or newer (found {version[0]}.{version[1]}). '
                      'Upgrade Ubuntu and retry.')
            for key in shell_features:
                fail(key, reason)
    if 'xremap' in ready:
        if not has_keyboard_access():
            if not apply:
                print('xremap: will ask separately before granting access to keyboard events and virtual input.')
            elif not sys.stdin.isatty() or os.environ.get('SSH_CONNECTION'):
                skip('xremap', 'Keyboard access was not approved. Run interactively to review.')
    if 'ghostty' in ready:
        directory = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'ghostty'
        if not (directory / 'config.ghostty').exists() and (directory / 'config').exists():
            skip('ghostty', 'Preserving legacy Ghostty config. Migrate it to config.ghostty first.')
    snap_pending = {feature for feature in ready & set(packages.SNAP)
                    if packages.snap_needed(feature)}
    required = packages.missing_packages(ready)
    if snap_pending and not shutil.which('snap'):
        required.append('snapd')
    if required and apply:
        subprocess.run(['sudo', 'apt-get', 'update'], check=True)
    packages.apt(required, apply)

    if 'copyq-settings' in ready and not os.access('/dev/uinput', os.W_OK):
        if not apply:
            print('copyq-settings: will ask separately before granting access to /dev/uinput for ydotool.')
        elif not sys.stdin.isatty() or os.environ.get('SSH_CONNECTION'):
            skip('copyq-settings', 'Input injection access was not approved. Run interactively to review.')
        else:
            try:
                granted = request_access('ydotool', 'inject keyboard and mouse input through /dev/uinput',
                                         [Path('/dev/uinput')])
            except ERRORS as error:
                fail('copyq-settings', error)
            else:
                if not granted:
                    skip('copyq-settings', 'Input injection access was not approved.')
                elif not os.access('/dev/uinput', os.W_OK):
                    fail('copyq-settings', 'No write access to /dev/uinput after installing the rule.')

    if ready & {'starship', 'ghostty-style'}:
        try:
            packages.terminal_font(apply)
        except ERRORS as error:
            failed['terminal-font'] = str(error)

    # Keep external installers independent of the Ubuntu package transaction.
    for feature in sorted(ready & {'insync', 'openlogi'}):
        try:
            packages.vendor_deb(feature, apply)
        except ERRORS as error:
            fail(feature, error)
    flameshot_features = sorted(ready & {'flameshot', 'flameshot-settings'})
    if flameshot_features:
        try:
            packages.flameshot(apply)
        except ERRORS as error:
            for feature in flameshot_features:
                fail(feature, error)
    if 'bitwarden-desktop' in ready:
        try:
            packages.bitwarden(apply)
        except ERRORS as error:
            fail('bitwarden-desktop', error)
    if 'global-menu' in ready:
        try:
            packages.global_menu(apply)
        except ERRORS as error:
            fail('global-menu', error)
    for feature in sorted(snap_pending):
        try:
            packages.snap_install(feature, apply)
        except ERRORS as error:
            fail(feature, error)

    lighting_ready = False
    lights = ready & LIGHTS
    if lights:
        try:
            lighting_ready = check_lighting(lights, apply)
        except ERRORS as error:
            for key in lights:
                skip(key, error)

    for feature in sorted(ready & system.FILES.keys()):
        if not apply and (packages.missing_packages({feature}) or
                          (feature in LIGHTS and not lighting_ready)):
            print(f'{feature}: final hardware check follows dependency installation.')
            continue
        try:
            system.check_feature(feature)
        except ERRORS as error:
            skip(feature, error)

    if ready & {'idle-dim', 'idle-lighting', 'xremap', 'copyq-settings'}:
        if subprocess.run(['systemctl', '--user', 'show-environment'], stdout=subprocess.DEVNULL).returncode:
            for feature in ready & {'idle-dim', 'idle-lighting', 'xremap', 'copyq-settings'}:
                skip(feature, 'No systemd user session.')

    config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    for feature in sorted(ready & toolset.APPS.keys()):
        try:
            if apply or not packages.missing_packages({feature}):
                toolset.plan([feature], Path.home(), config, data)
        except ERRORS as error:
            skip(feature, error)
    if 'thunar' in ready and (apply or not packages.missing_packages({'thunar'})):
        try:
            thunar.setting_changes()
        except ERRORS as error:
            skip('thunar', error)
    if 'xremap' in ready:
        try:
            packages.binary('xremap', Path.home() / '.local/bin/xremap', apply)
        except ERRORS as error:
            fail('xremap', error)
    if apply and ready & (packages.DESKTOP | {'xremap'}):
        backup_desktop()
    ensure_extensions(ready, apply, fail)
    ensure_local_extensions(ready, apply, fail)
    if 'theme' in ready:
        try:
            theme.install(apply)
        except ERRORS as error:
            fail('theme', error)
    return ready, skipped, failed


def main():
    mode, *features = sys.argv[1:]
    if mode == '--verify':
        expected = {uuid for key in features for uuid in EXTENSIONS.get(key, ())}
        if expected:
            for uuid in sorted(expected - extensions('--active')):
                wait_for_extension(uuid, active=True, timeout=10)
            print(f'Verified {len(expected)} active GNOME extensions.')
        if 'theme' in features:
            theme.install(False)
        return
    if mode not in ('--check', '--apply') or os.geteuid() == 0:
        sys.exit('Use install.sh as your desktop user.')
    if mode == '--apply' and (set(features).intersection(EXTENSIONS) or 'theme' in features) and screensaver_active():
        sys.exit('Unlock your GNOME desktop and keep it active during extension setup. Then retry.')
    ready, skipped, failed = prepare(features, mode == '--apply')
    # stdout remains attached to the terminal for package managers and sudo.
    with os.fdopen(3, 'w') as result:
        for key in sorted(set(features) | set(failed)):
            if key in ready:
                print('ready', key, file=result)
            else:
                status, reason = ('failed', failed[key]) if key in failed else ('skipped', skipped[key])
                print(status, key, ' '.join(reason.split()), file=result)


if __name__ == '__main__':
    try:
        main()
    except (EOFError, *ERRORS) as error:
        sys.exit(f'Dependency setup failed: {error}')
