# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Grant input access only for the final, verified xremap installation."""
from pathlib import Path
import subprocess
import sys
import time

from . import prepare

UNIT = 'xremap.service'
RULE = Path('/etc/udev/rules.d/71-fw16-xremap.rules')


def unit_state(action):
    return subprocess.run(['systemctl', '--user', action, '--quiet', UNIT]).returncode == 0


def restore_access(previous):
    # Only undo the grant created in this attempt. Device nodes may be replaced
    # by hotplug, so never restore an ACL to a different device.
    if RULE.is_symlink() or RULE.read_bytes() != Path(__file__).with_name(RULE.name).read_bytes():
        raise ValueError(f'Unexpected device rule at {RULE}. Review it manually.')
    subprocess.run(['sudo', 'unlink', RULE], check=True)
    subprocess.run(['sudo', 'udevadm', 'control', '--reload-rules'], check=True)
    for device, (inode, acl) in previous.items():
        if device.exists() and device.stat().st_ino == inode:
            subprocess.run(['sudo', 'setfacl', '--set-file=-', device], input=acl, check=True)


def install():
    uuid, = prepare.EXTENSIONS['xremap']
    subprocess.run(['gnome-extensions', 'enable', uuid], check=True)
    prepare.wait_for_extension(uuid, active=True, timeout=15)
    enabled, active = unit_state('is-enabled'), unit_state('is-active')
    previous = {}
    attempted = False
    try:
        if not prepare.has_keyboard_access():
            devices = prepare.keyboard_devices()
            if not devices[0].exists() or len(devices) < 2:
                raise ValueError('No keyboard or /dev/uinput device found.')
            if RULE.is_symlink() or RULE.exists():
                raise ValueError(f'Check existing device policy at {RULE}.')
            previous = {node: (node.stat().st_ino, subprocess.check_output(
                ['getfacl', '-cn', '--absolute-names', node])) for node in devices}
            if not prepare.request_access('xremap', 'read keyboard and mouse events and inject virtual input', devices):
                return False
            if not prepare.has_keyboard_access():
                raise ValueError('Keyboard access unavailable in this session.')
        attempted = True
        subprocess.run(['ansible-playbook', '-i', 'localhost,', '-e',
                        'ansible_python_interpreter=/usr/bin/python3',
                        'ansible/workstation.yml', '--tags', 'xremap'], check=True)
        # Catch immediate service crashes instead of accepting an enable symlink.
        time.sleep(2)
        restarts = subprocess.check_output(
            ['systemctl', '--user', 'show', '-p', 'NRestarts', '--value', UNIT], text=True)
        if not unit_state('is-enabled') or not unit_state('is-active') or restarts.strip() != '0':
            raise ValueError('Check journalctl --user -u xremap.service for startup errors.')
        return True
    except BaseException:
        if attempted:
            if not active:
                subprocess.run(['systemctl', '--user', 'stop', UNIT])
            if not enabled:
                subprocess.run(['systemctl', '--user', 'disable', UNIT])
        if previous and RULE.exists():
            print('Reverting new keyboard access rule and device permissions.', file=sys.stderr)
            restore_access(previous)
        raise


if __name__ == '__main__':
    try:
        if not install():
            sys.exit(2)
    except (EOFError, *prepare.ERRORS) as error:
        sys.exit(f'xremap: {error}')
