# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install selected Framework system files, preserving the original state per feature."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STATE = Path('/var/lib/fw16-service-pack')
HARDWARE = ROOT / 'hardware-firmware'
GRUB_DROPIN = Path('/etc/default/grub.d/99-fw16-amdgpu-dcdebugmask.cfg')
GRUB_CONFIG = Path('/boot/grub/grub.cfg')
POWER = ROOT / 'fw16-power-mgmt'
KEYBOARD = HARDWARE / 'kb-backlight'
NUMLOCK = HARDWARE / 'luks-numlock'
SBIN = Path('/usr/local/sbin')
UNITS = Path('/etc/systemd/system')
HOOKS = Path('/usr/lib/systemd/system-sleep')
SERVICES = {
    'touchpad-recovery': 'fw16-touchpad-recover.service',
    'profiles': 'fw16-power-profile-auto.service',
    'boot-brightness': 'fw16-screen-brightness-100.service',
    'boot-lighting': 'fw16-backlight-sync.service',
}


def service_files(directory, feature):
    service = SERVICES[feature]
    helper = service.removesuffix('.service')
    return {UNITS / service: directory / service, SBIN / helper: directory / helper}


FILES = {
    'touchpad-recovery': service_files(HARDWARE / 'touchpad-i2c-hid', 'touchpad-recovery'),
    'panel-replay': {GRUB_DROPIN: HARDWARE / 'grub.d' / GRUB_DROPIN.name},
    'profiles': service_files(POWER / 'power-profiles', 'profiles'),
    'boot-brightness': service_files(POWER / 'power-profiles', 'boot-brightness'),
    'sleep': {
        Path('/etc/systemd/logind.conf.d/60-fw16-lid-hibernate.conf'): POWER / 'sleep/60-fw16-lid-hibernate.conf',
        Path('/etc/systemd/sleep.conf.d/60-fw16-sleep.conf'): POWER / 'sleep/60-fw16-sleep.conf',
    },
    'display-recovery': {
        SBIN / 'fw16-display-mode-nudge': POWER / 'display-recovery/fw16-display-mode-nudge',
        HOOKS / 'fw16-display-mode-nudge': POWER / 'display-recovery/fw16-display-mode-nudge-sleep-hook',
    },
    'hibernate-wifi': {HOOKS / 'fw16-hibernate-wifi': POWER / 'hibernate-wifi/fw16-hibernate-wifi'},
    'boot-lighting': {
        **service_files(KEYBOARD, 'boot-lighting'),
        Path('/etc/default/fw16-backlight'): KEYBOARD / 'fw16-backlight',
    },
    'shutdown-lighting': {
        SBIN / name: KEYBOARD / name for name in
        ('fw16-before-bootloader', 'fw16-backlight-solid-on', 'fw16-reboot', 'fw16-poweroff')
    },
    'numlock': {
        Path('/etc/initramfs-tools/hooks/fw16-numlock'): NUMLOCK / 'hooks/fw16-numlock',
        Path('/etc/initramfs-tools/scripts/init-premount/fw16-numlock'): NUMLOCK / 'init-premount/fw16-numlock',
    },
    'fingerprint-auth': {},
}
PAM_COMMON_AUTH = Path('/etc/pam.d/common-auth')
PAM_FILES = (
    PAM_COMMON_AUTH,
    *(Path('/etc/pam.d') / f'common-{name}'
      for name in ('account', 'password', 'session', 'session-noninteractive')),
    *(Path('/var/lib/pam') / name
      for name in ('auth', 'account', 'password', 'session', 'session-noninteractive', 'seen')),
)


def run(*args):
    subprocess.run(args, check=True)


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def backlight():
    panels = [p.name for p in Path('/sys/class/backlight').glob('*')
              if (p / 'brightness').exists() and (p / 'max_brightness').exists()]
    if len(panels) != 1 or not re.fullmatch('[a-zA-Z0-9_]+', panels[0]):
        raise ValueError('Expected one identifiable panel backlight.')
    return panels[0]


def check(features):
    errors = []
    for feature in features:
        try:
            check_feature(feature)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            errors.append(f'{feature}: {error}')
    if errors:
        raise ValueError('\n'.join(errors))


def check_feature(feature):
    required = {'systemctl'}
    if feature == 'profiles':
        required.update(['powerprofilesctl', 'gsettings', 'runuser'])
        types = {p.read_text().strip() for p in Path('/sys/class/power_supply').glob('*/type')}
        if not {'Mains', 'Battery'} <= types:
            raise ValueError('Power profiles require an AC supply and a battery.')
    if feature == 'boot-brightness':
        print('Panel backlight', backlight())
    if feature in ('boot-lighting', 'shutdown-lighting'):
        devices = output('/usr/local/bin/qmk_hid', '-l').lower().splitlines()
        if not {'32ac:0012', '32ac:0014'} <= set(devices):
            raise ValueError('Connect the Framework keyboard and numpad and verify qmk_hid access.')
    if feature == 'hibernate-wifi':
        required.add('nmcli')
    if feature == 'numlock':
        required.update(['/usr/sbin/update-initramfs', 'lsinitramfs', '/usr/bin/setleds'])
    if feature == 'fingerprint-auth':
        required.update(['fprintd-list', 'pam-auth-update'])
    if feature == 'display-recovery':
        required.add('systemd-run')
        result = subprocess.run([POWER / 'display-recovery/fw16-display-mode-nudge', '--check'])
        if result.returncode:
            raise ValueError('Check the GNOME display mode and python3-gi.')
    if feature == 'sleep':
        if 'disk' not in Path('/sys/power/state').read_text().split():
            raise ValueError('Kernel hibernation unavailable. Omit sleep until disk appears in /sys/power/state.')
        resume = Path('/sys/power/resume').read_text().strip()
        swaps = Path('/proc/swaps').read_text().splitlines()[1:]
        devices = set()
        for row in swaps:
            path, kind, *_ = row.split()
            info = Path(path).stat()
            device = info.st_rdev if kind == 'partition' else info.st_dev
            devices.add(f'{os.major(device)}:{os.minor(device)}')
        if resume == '0:0' or resume not in devices:
            raise ValueError('Configure an active swap device matching /sys/power/resume first.')
        if output('busctl', 'call', 'org.freedesktop.login1', '/org/freedesktop/login1',
                  'org.freedesktop.login1.Manager', 'CanHibernate') != 's "yes"':
            raise ValueError('systemd-logind did not confirm hibernation support.')
    if feature == 'touchpad-recovery':
        if not Path('/sys/bus/i2c/devices/i2c-PIXA3854:00').is_dir() or not Path(
                '/sys/bus/i2c/drivers/i2c_hid_acpi/bind').exists():
            raise ValueError('Requires the PIXA3854 touchpad and i2c_hid_acpi driver.')
    if feature == 'panel-replay':
        required.add('/usr/sbin/update-grub')
        if not any('PCI_ID=1002:15BF' in p.read_text().upper().splitlines()
                   for p in Path('/sys/class/drm').glob('card[0-9]*/device/uevent')):
            raise ValueError('Requires the Radeon 780M (1002:15bf).')
        configs = [Path('/etc/default/grub'), *GRUB_DROPIN.parent.glob('*.cfg')]
        for path in configs:
            if path != GRUB_DROPIN and any('amdgpu.dcdebugmask=' in line.split('#')[0]
                                          for line in path.read_text().splitlines()):
                raise ValueError(f'Conflicting amdgpu.dcdebugmask in {path}.')
    for command in sorted(required):
        if not shutil.which(command):
            raise ValueError(f'Missing prerequisite: {command}')
    if feature == 'fingerprint-auth':
        result = subprocess.run(
            ['fprintd-list', pwd.getpwuid(os.getuid()).pw_name],
            text=True, capture_output=True)
        output_text = result.stdout + result.stderr
        if result.returncode or not re.search(r'found [1-9][0-9]* devices', output_text, re.I):
            raise ValueError('No fingerprint reader detected.')
        if 'Fingerprints for user' not in output_text or '#0:' not in output_text:
            print('No fingerprint enrolled. Run fprintd-enroll before using fingerprint authentication.')
    if feature == 'profiles':
        run('powerprofilesctl', 'get')
        profiles = output('powerprofilesctl', 'list')
        if not all(name + ':' in profiles for name in ('performance', 'balanced', 'power-saver')):
            raise ValueError('The power manager must support performance, balanced and power-saver.')
    for source in FILES[feature].values():
        if not source.is_file():
            raise ValueError(f'Missing installer file: {source}')
    print(f'Checked {feature}')


def file_state(path):
    if path.is_symlink():
        raise ValueError(f'Cannot manage symlink {path}')
    if not path.exists():
        return None
    info = path.stat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f'Expected a regular file at {path}')
    return dict(text=path.read_bytes().decode(), mode=stat.S_IMODE(info.st_mode),
                uid=info.st_uid, gid=info.st_gid)


def replace_file(path, data):
    if file_state(path) == data:
        return
    if data is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            tmp.write(data['text'])
            tmp.flush()
            os.fchown(tmp.fileno(), data['uid'], data['gid'])
            os.fchmod(tmp.fileno(), data['mode'])
            os.fsync(tmp.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def snapshot(feature):
    paths = PAM_FILES if feature == 'fingerprint-auth' else tuple(FILES[feature])
    state = {'files': {str(p): file_state(p) for p in paths}}
    if feature in SERVICES:
        unit = SERVICES[feature]
        for prop in ('enabled', 'active'):
            state[prop] = subprocess.run(['systemctl', 'is-' + prop, '--quiet', unit]).returncode == 0
    return state


def desired(feature, uid):
    if feature == 'fingerprint-auth':
        return {'files': {}, 'pam': True}
    files = {}
    for dest, source in FILES[feature].items():
        text = source.read_text().replace('@DESKTOP_UID@', str(uid))
        if '@BACKLIGHT@' in text:
            text = text.replace('@BACKLIGHT@', backlight())
        mode = 0o755 if dest.parent in (SBIN, HOOKS) or feature == 'numlock' else 0o644
        files[str(dest)] = dict(text=text, mode=mode, uid=0, gid=0)
    return dict(files=files, enabled=True, active=feature == 'profiles')


def rebuild_boot_image(verify):
    run('/usr/sbin/update-initramfs', '-u', '-k', 'all')
    if verify:
        images = [p for p in Path('/boot').glob('initrd.img-*')
                  if Path('/lib/modules', p.name.removeprefix('initrd.img-')).is_dir()]
        if not images:
            raise ValueError('No initramfs image found after rebuild.')
        for image in images:
            entries = output('lsinitramfs', image).splitlines()
            if 'scripts/init-premount/fw16-numlock' not in entries or not any(
                    name.endswith('/setleds') for name in entries):
                raise ValueError(f'Keypad hook or setleds missing from {image}')


def apply_state(feature, state, verify_boot=False):
    if feature == 'fingerprint-auth':
        if state.get('pam'):
            run('pam-auth-update', '--enable', 'fprintd')
            common = PAM_COMMON_AUTH.read_text()
            if 'pam_fprintd.so' not in common or 'pam_unix.so' not in common:
                raise ValueError('PAM fingerprint setup did not keep the password fallback.')
            print('Enabled fingerprint authentication in PAM.')
        else:
            for name, data in state.get('files', {}).items():
                replace_file(Path(name), data)
                if file_state(Path(name)) != data:
                    raise ValueError(f'Failed to verify {name}')
        return
    unit = SERVICES.get(feature)
    if unit and (UNITS / unit).exists():
        if not state['enabled']:
            run('systemctl', 'disable', unit)
        if feature == 'profiles' and not state['active']:
            run('systemctl', 'stop', unit)
    for path in FILES[feature]:
        data = state['files'][str(path)]
        replace_file(path, data)
        if file_state(path) != data:
            raise ValueError(f'Failed to verify {path}')
    if unit:
        run('systemctl', 'daemon-reload')
        if state['enabled']:
            run('systemctl', 'enable', unit)
            run('systemctl', 'is-enabled', '--quiet', unit)
        if feature == 'profiles' and state['active']:
            run('systemctl', 'restart', unit)
            run('systemctl', 'is-active', '--quiet', unit)
    if feature == 'numlock':
        rebuild_boot_image(verify_boot)
    if feature == 'panel-replay':
        run('/usr/sbin/update-grub')
        if verify_boot:
            kernel_lines = [line.split() for line in GRUB_CONFIG.read_text().splitlines()
                            if line.lstrip().startswith(('linux ', 'linuxefi ', 'linux\t'))]
            if not any('amdgpu.dcdebugmask=0x410' in args for args in kernel_lines):
                raise ValueError('Missing AMD workaround in generated GRUB kernel entries.')


def save(path, data):
    replace_file(path, dict(text=json.dumps(data), mode=0o600, uid=0, gid=0))


def install(features, uid, uninstall):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        journal = STATE / 'pending.json'
        records = STATE / 'originals.json'
        if journal.exists():
            print('Recovering interrupted installation')
            recover(journal, records)
        originals = json.loads(records.read_text()) if records.exists() else {}
        before = {}
        targets = {}
        for feature in features:
            if uninstall and feature not in originals:
                print(f'Skipping {feature}: no saved installation')
                continue
            before[feature] = snapshot(feature)
            targets[feature] = originals[feature] if uninstall else desired(feature, uid)
            if feature == 'panel-replay' and not uninstall:
                existing = before[feature]['files'][str(GRUB_DROPIN)]
                if (existing and feature not in originals and
                        existing['text'] != targets[feature]['files'][str(GRUB_DROPIN)]['text']):
                    raise ValueError(f'Inspect custom boot settings in {GRUB_DROPIN} first.')
        if not targets:
            return
        pending = dict(before={}, originals=originals.copy())
        try:
            for feature, target in targets.items():
                pending['before'][feature] = before[feature]
                save(journal, pending)
                apply_state(feature, target, verify_boot=not uninstall)
                if uninstall:
                    del originals[feature]
                else:
                    originals.setdefault(feature, before[feature])
                print(f'Verified {feature}')
            save(records, originals)
            journal.unlink()
        except BaseException:
            print('Restoring previous system configuration', file=sys.stderr)
            if journal.exists():
                recover(journal, records)
            raise


def recover(journal, records):
    pending = json.loads(journal.read_text())
    failed = []
    for feature, state in reversed(pending['before'].items()):
        try:
            apply_state(feature, state)
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            failed.append(f'{feature}: {error}')
    if failed:
        raise ValueError(f'Incomplete recovery ({journal}): ' + ', '.join(failed))
    save(records, pending['originals'])
    journal.unlink()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['check', 'install', 'uninstall'])
    parser.add_argument('features', nargs='+', choices=FILES)
    args = parser.parse_args()
    if args.action == 'check':
        check(args.features)
        return
    if os.geteuid() != 0 or not os.environ.get('SUDO_UID'):
        parser.error('Use install.sh as your desktop user.')
    os.environ['PATH'] = '/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin'
    install(args.features, int(os.environ['SUDO_UID']), args.action == 'uninstall')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'Framework installer: {error}')
