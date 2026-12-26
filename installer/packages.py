# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve Ubuntu packages and pinned upstream artifacts for selected features."""

import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# Use fixed HTTPS URLs and verify bytes before unpacking or invoking dpkg.
DOWNLOADS = {
    'RobotoMono': (
        'https://github.com/ryanoasis/nerd-fonts/releases/download/v3.5.1/RobotoMono.zip',
        'b5db570b0b2bf5a3a62911aeefd2c8df91a12dcb66261169e7353f984002d5b7'),
    'openlogi': (
        'https://github.com/AprilNEA/OpenLogi/releases/download/v0.9.0/openlogi-v0.9.0-linux-amd64.deb',
        'a53d485ba25db1dc71c3d49f82eee0ce9ba8b449f05a50f110895b310ef2cefb'),
    'insync': (
        'https://apt.insync.io/ubuntu/pool/non-free/i/insync/insync_3.9.12.60053-resolute_amd64.deb',
        '7512432eab665aad2278496c35cbe9c9109ab43c9a333d58337a4a391b502816'),
    'xremap': (
        'https://github.com/xremap/xremap/releases/download/v0.15.21/xremap-linux-x86_64-gnome.zip',
        '2a3915d1855e05947850a43a0c4ee2a2c66ecf58c567dc6f1c04e36cdea3871a'),
    'qmk_hid': (
        'https://github.com/FrameworkComputer/qmk_hid/releases/download/v0.1.11/qmk_hid_linux_v0.1.11.zip',
        '57460728df3777d0abd2f2b464dea898c1fdc1cc6524ede1c2854fa9c8f027dc'),
}

# An executable already supplied by another installation satisfies the requirement.
COMMANDS = {
    'ansible-playbook': 'ansible-core', 'dconf': 'dconf-cli', 'lspci': 'pciutils',
    'powerprofilesctl': 'power-profiles-daemon', 'gdbus': 'libglib2.0-bin',
    'gsettings': 'libglib2.0-bin', 'nmcli': 'network-manager', 'pgrep': 'procps',
    'setfacl': 'acl', 'fc-match': 'fontconfig', 'snap': 'snapd', 'setleds': 'kbd', 'lsinitramfs': 'initramfs-tools-core',
    '/usr/sbin/update-initramfs': 'initramfs-tools',
}
ANSIBLE = {'ghostty', 'readline', 'vscode', 'xremap', 'thunar', 'copyq', 'flameshot'}
DESKTOP = {'mouse', 'touchpad', 'arcmenu', 'workspaces', 'dock', 'shortcuts', 'thunar',
           'copyq', 'flameshot', 'preferences', 'extensions', 'legacy-preferences', 'vitals'}
REQUIREMENTS = {
    'xremap': 'setfacl', 'driver-snapshot': 'lspci gdbus', 'diagnostics': 'powerprofilesctl upower pgrep',
    'idle-dim': 'powerprofilesctl gdbus gsettings', 'idle-lighting': 'gdbus',
    'profiles': 'powerprofilesctl gsettings', 'hibernate-wifi': 'nmcli',
    'numlock': 'setleds lsinitramfs /usr/sbin/update-initramfs',
    'thunar': 'thunar gsettings', 'copyq': 'copyq gsettings', 'flameshot': 'flameshot gsettings',
    'ghostty': 'ghostty', 'ghostty-style': 'ghostty fc-match', 'starship': 'starship fc-match',
    'copyq-settings': 'copyq pgrep', 'flameshot-settings': 'flameshot pgrep',
    'display-recovery': 'gdbus', 'bitwarden-desktop': 'snap',
}


def installed(package):
    result = subprocess.run(['dpkg-query', '-W', '-f=${db:Status-Status}', package],
                            text=True, capture_output=True)
    return result.stdout.strip() == 'installed'


def missing_packages(features):
    required = set()
    for feature in features:
        commands = REQUIREMENTS.get(feature, '').split()
        if feature in ANSIBLE:
            commands.append('ansible-playbook')
        if feature in DESKTOP or feature == 'xremap':
            commands += ['dconf', 'gsettings', 'gdbus']
        for command in commands:
            if not shutil.which(command):
                required.add(COMMANDS.get(command, command))
    if 'display-recovery' in features:
        required.add('python3-gi')
    if 'bash-customs' in features:
        required.add('bash-completion')
    if 'apt-packages' in features:
        for line in (ROOT / 'workstation-toolset/apt/packages.txt').read_text().splitlines():
            package = line.strip()
            if not package or package.startswith('#'):
                continue
            if not re.fullmatch('[a-z0-9][a-z0-9.+-]*[a-z0-9]', package):
                raise ValueError(f'Invalid APT package: {package}')
            required.add(package)
    return sorted(name for name in required if not installed(name))


def apt(packages, apply):
    if not packages:
        return
    print('APT dependencies:', ' '.join(packages), flush=True)
    args = ['--no-remove', 'install', *packages]
    result = subprocess.run(['apt-get', '--simulate', *args], text=True, stdout=subprocess.PIPE)
    if result.returncode:
        print(result.stdout)
        raise ValueError('APT simulation failed. Check package sources and available versions.')
    if apply:
        subprocess.run(['sudo', 'apt-get', '-y', *args], check=True)


def download(name, directory):
    url, digest = DOWNLOADS[name]
    if platform.machine() != 'x86_64':
        raise ValueError(f'{name} download requires x86-64.')
    if name == 'insync' and platform.freedesktop_os_release().get('VERSION_CODENAME') != 'resolute':
        raise ValueError('The pinned Insync build targets Ubuntu 26.04.')
    path = directory / url.rsplit('/', 1)[1]
    print(f'Downloading {url}', flush=True)
    with urllib.request.urlopen(url, timeout=60) as response, path.open('xb') as dest:
        shutil.copyfileobj(response, dest)
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError(f'{name} SHA-256 mismatch. Refusing installation.')
    return path


def terminal_font(apply):
    family = 'RobotoMono Nerd Font Mono'
    if shutil.which('fc-match') and family in subprocess.check_output(
            ['fc-match', '--format', '%{family}', family], text=True).split(','):
        return
    if not apply:
        print(f'Would install {family} for the current user.')
        return
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    if not data.is_absolute():
        raise ValueError('XDG_DATA_HOME must be absolute.')
    dest = data / 'fonts/fw16-roboto-mono'
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(download('RobotoMono', Path(tmp))) as archive:
            dest.mkdir(parents=True, exist_ok=True)
            for style in ('Regular', 'Bold', 'Italic', 'BoldItalic'):
                filename = f'RobotoMonoNerdFontMono-{style}.ttf'
                if not (dest / filename).exists():
                    with (dest / filename).open('xb') as out:
                        out.write(archive.read(filename))
    subprocess.run(['fc-cache', str(dest)], check=True)


def vendor_deb(name, apply):
    if shutil.which(name) or installed(name):
        return
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    local = data / 'fw16-service-pack/packages' / (name + '.deb')
    if not apply and not local.is_file():
        print(f'Would download and verify {DOWNLOADS[name][0]}')
        return
    # APT drops privileges to _apt. Stage only the DEB in a traversable
    # directory, even when HOME or TMPDIR is private. Never chmod the original.
    with tempfile.TemporaryDirectory(prefix='fw16-apt-', dir='/tmp') as tmp:
        if local.is_file():
            if not local.is_absolute():
                raise ValueError('XDG_DATA_HOME must be absolute.')
            print(f'Using local vendor package {local}')
            package = Path(tmp) / local.name
            shutil.copyfile(local, package)
        else:
            package = download(name, Path(tmp))
        if subprocess.check_output(['dpkg-deb', '-f', package, 'Package'], text=True).strip() != name:
            raise ValueError(f'Unexpected package at {package}')
        package.chmod(0o644)
        Path(tmp).chmod(0o711)
        apt([str(package)], apply)


def binary(name, path, apply):
    if path.exists() or path.is_symlink():
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError(f'Cannot use existing {path}')
        return
    if not apply:
        print(f'Would install verified {name} at {path}')
        return
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / name
        with zipfile.ZipFile(download(name, Path(tmp))) as archive:
            source.write_bytes(archive.read(name))
        prefix = ['sudo'] if name == 'qmk_hid' else []
        subprocess.run([*prefix, 'install', '-D', '-m', '0755', source, path], check=True)
