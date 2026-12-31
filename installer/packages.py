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
import tarfile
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
# Flameshot 15 provides monitor selection and fixes mixed-origin layouts, but
# Ubuntu 26.04 still ships 13.3. Build the pinned v15.0.0 source with the
# pinned pin-window zoom rendering patch; keep this version above 15.0.0-1 so
# an installed unpatched artifact is upgraded.
FLAMESHOT_VERSION = '15.0.0-1+fw16.3'
FLAMESHOT_SOURCE = (
    'https://codeload.github.com/flameshot-org/flameshot/tar.gz/'
    'f4f2e4e879f0e9b4cb7efb59f6b3f44ed05b1843',
    '968856bf12175a6b509d130a81162562f94a62f18f5e76732a5e6f4c4e0d092c',
)
FLAMESHOT_DEPENDENCIES = (
    (
        'Qt-Color-Widgets',
        'https://gitlab.com/mattbas/Qt-Color-Widgets/-/archive/'
        '5d52e907e50dc88cf969b41cea44665ff6c475b1/'
        'Qt-Color-Widgets-5d52e907e50dc88cf969b41cea44665ff6c475b1.tar.gz',
        '99edd39dca0367b1cfd388bf031c4915137580bd73f87c65f7720b8a4af14efa',
    ),
    (
        'KDSingleApplication',
        'https://codeload.github.com/KDAB/KDSingleApplication/tar.gz/refs/tags/v1.2.1',
        'e3254ce9dc5ecf6d61ef83264bc61d486a307f0e3c9ed1bb2176f068cdbcbe09',
    ),
)
FLAMESHOT_PATCH = ROOT / 'workstation-toolset/flameshot/pin-zoom-flicker.patch'
FLAMESHOT_DEPENDS = (
    'libc6 (>= 2.35), libgcc-s1 (>= 11), libstdc++6 (>= 11), '
    'hicolor-icon-theme, qt6-qpa-plugins (>= 6.2.4~), '
    'libqt6core6 (>= 6.2.4~), libqt6dbus6 (>= 6.2.4~), '
    'libqt6gui6 (>= 6.2.4~), libqt6network6 (>= 6.2.4~), '
    'libqt6widgets6 (>= 6.2.4~), libqt6svg6 (>= 6.2.4~)'
)
# Orbit Global Menu publishes no release or distro package. Build its
# companion daemon's architecture-independent deb from a pinned commit.
GLOBAL_MENU_VERSION = '1.2.0'
GLOBAL_MENU = (
    'https://codeload.github.com/Unmade760/orbit-global-menu/tar.gz/'
    'fc2150e6e4c3275dbcb05cab4a428566f4faf62e',
    '3c84ad808263cf5846123ab721644d057d95ef2457d16fbef48f2446b3c071db',
)
# WhiteSur themes are pinned to the commits matching the tested GNOME 50 desktop.
WHITESUR_GTK = (
    'https://codeload.github.com/vinceliuice/WhiteSur-gtk-theme/tar.gz/'
    '99247ecd219bdc1c7409baff062b4aafcf1102a7',
    '5c450592ff55bcae98b19d6408d1462288d81e8787b5ef3a96b445a1a35429d2',
)
WHITESUR_ICONS = (
    'https://codeload.github.com/vinceliuice/WhiteSur-icon-theme/tar.gz/'
    '73d8040da51a9ed74e47c7366e7e9ff437601a5c',
    '96661649071d8a9664b40d42abea75286175234473106156e9a4b25f54e6cb0c',
)
BITWARDEN_VERSION = '2026.11.2'
BITWARDEN = (
    'https://github.com/bitwarden/clients/releases/download/desktop-v2026.11.2/'
    'bit-Bitwarden-2026.11.2-amd64.deb',
    '8b74ca4a30f2e2c0def160140484bd674179e9fcaca59c4c1bd6e36d9bce814d',
)

# An executable already supplied by another installation satisfies the requirement.
COMMANDS = {
    'ansible-playbook': 'ansible-core', 'dconf': 'dconf-cli', 'lspci': 'pciutils',
    'powerprofilesctl': 'power-profiles-daemon', 'gdbus': 'libglib2.0-bin',
    'gsettings': 'libglib2.0-bin', 'xdg-mime': 'xdg-utils', 'xfconf-query': 'xfconf',
    'nmcli': 'network-manager', 'pgrep': 'procps',
    'setfacl': 'acl', 'fc-match': 'fontconfig', 'snap': 'snapd', 'setleds': 'kbd', 'lsinitramfs': 'initramfs-tools-core',
    '/usr/sbin/update-initramfs': 'initramfs-tools',
}
ANSIBLE = {'ghostty', 'readline', 'vscode', 'xremap', 'thunar', 'copyq', 'flameshot'}
DESKTOP = {'mouse', 'touchpad', 'arcmenu', 'workspaces', 'dock', 'shortcuts', 'thunar',
           'copyq', 'flameshot', 'preferences', 'extensions', 'legacy-preferences', 'vitals',
           'global-menu', 'multimonitor-bar', 'theme'}
REQUIREMENTS = {
    'xremap': 'setfacl', 'driver-snapshot': 'lspci gdbus', 'diagnostics': 'powerprofilesctl upower pgrep',
    'idle-dim': 'powerprofilesctl gdbus gsettings', 'idle-lighting': 'gdbus',
    'profiles': 'powerprofilesctl gsettings', 'hibernate-wifi': 'nmcli',
    'numlock': 'setleds lsinitramfs /usr/sbin/update-initramfs',
    'thunar': 'thunar gsettings xfconf-query xdg-mime', 'copyq': 'copyq gsettings', 'flameshot': 'flameshot gsettings',
    'ghostty': 'ghostty', 'ghostty-style': 'ghostty fc-match', 'starship': 'starship fc-match',
    'copyq-settings': 'copyq pgrep ydotool', 'flameshot-settings': 'flameshot gsettings pgrep',
    'mousepad-settings': 'mousepad gsettings xdg-mime',
    'display-recovery': 'gdbus',
}
PACKAGE_REQUIREMENTS = {
    'vitals': ('gir1.2-gtop-2.0',),
    'copyq-settings': ('python3-pygments',),
    'global-menu': ('appmenu-gtk3-module', 'gir1.2-gtk-3.0', 'make',
                    'python3-dbus', 'python3-gi', 'python3-setuptools'),
    'theme': ('gnome-shell-extension-user-theme', 'gtk-update-icon-cache',
              'libglib2.0-dev-bin', 'libxml2-utils', 'sassc'),
    'extensions': ('gnome-shell-extension-user-theme',),
    'fingerprint-auth': ('fprintd', 'libfprint-2-2', 'libfprint-2-tod1', 'libpam-fprintd'),
    'bitwarden-desktop': ('libsecret-1-0',),
    'flameshot': ('cmake', 'g++', 'make', 'patch', 'libgl-dev', 'qt6-base-dev',
                  'qt6-l10n-tools', 'qt6-svg-dev', 'qt6-tools-dev', 'qt6-tools-dev-tools'),
    'flameshot-settings': ('cmake', 'g++', 'make', 'patch', 'libgl-dev', 'qt6-base-dev',
                           'qt6-l10n-tools', 'qt6-svg-dev', 'qt6-tools-dev', 'qt6-tools-dev-tools'),
}
SNAP = {
    'vscode': ('code', ('--classic',)),
}


def installed(package):
    result = subprocess.run(['dpkg-query', '-W', '-f=${db:Status-Status}', package],
                            text=True, capture_output=True)
    return result.stdout.strip() == 'installed'


def package_version(package):
    result = subprocess.run(
        ['dpkg-query', '-W', '-f=${db:Status-Status} ${Version}', package],
        text=True, capture_output=True)
    status, _, version = result.stdout.partition(' ')
    if result.returncode or status != 'installed' or not version:
        return None
    return version


def version_at_least(version, minimum):
    return subprocess.run(
        ['dpkg', '--compare-versions', version, 'ge', minimum]).returncode == 0


def missing_packages(features):
    required = set()
    for feature in features:
        for package in PACKAGE_REQUIREMENTS.get(feature, ()):
            if not installed(package):
                required.add(package)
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


def snap_needed(feature):
    name, _ = SNAP[feature]
    return not shutil.which(name) and not os.access(f'/snap/bin/{name}', os.X_OK)


def snap_install(feature, apply):
    name, options = SNAP[feature]
    if not apply:
        print(f'Would install {name} Snap.')
        return
    subprocess.run(['sudo', 'snap', 'install', name, *options], check=True)


def bitwarden(apply):
    current = package_version('bitwarden')
    if current and version_at_least(current, BITWARDEN_VERSION):
        return
    if platform.machine() != 'x86_64':
        raise ValueError('The pinned Bitwarden package requires x86-64.')
    url, digest = BITWARDEN
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    local = data / 'fw16-service-pack/packages/bitwarden.deb'
    if not apply and not local.is_file():
        print(f'Would download and verify Bitwarden Desktop {BITWARDEN_VERSION} from {url}')
        return
    with tempfile.TemporaryDirectory(prefix='fw16-apt-', dir='/tmp') as tmp:
        directory = Path(tmp)
        if local.is_file():
            if not local.is_absolute():
                raise ValueError('XDG_DATA_HOME must be absolute.')
            print(f'Using local vendor package {local}')
            package = directory / 'bitwarden.deb'
            shutil.copyfile(local, package)
            downloaded = False
        else:
            print(f'Downloading {url}', flush=True)
            package = directory / url.rsplit('/', 1)[1]
            with urllib.request.urlopen(url, timeout=180) as response, package.open('xb') as destination:
                shutil.copyfileobj(response, destination)
            with package.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                    raise ValueError('Bitwarden package SHA-256 mismatch. Refusing installation.')
            downloaded = True
        if subprocess.check_output(
                ['dpkg-deb', '-f', package, 'Package'], text=True).strip() != 'bitwarden':
            raise ValueError(f'Unexpected package at {package}')
        if downloaded and subprocess.check_output(
                ['dpkg-deb', '-f', package, 'Version'], text=True).strip() != BITWARDEN_VERSION:
            raise ValueError(f'Unexpected Bitwarden version at {package}')
        package.chmod(0o644)
        directory.chmod(0o711)
        apt([str(package)], apply)


def apt(packages, apply, recommends=True):
    if not packages:
        return
    print('APT dependencies:', ' '.join(packages), flush=True)
    options = ['--no-remove'] + ([] if recommends else ['--no-install-recommends'])
    args = [*options, 'install', *packages]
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


FONT_FAMILY = 'RobotoMono Nerd Font Mono'
FONT_MARKERS = (
    'RobotoMonoNerdFont-Regular.ttf',
    'RobotoMonoNerdFontMono-Regular.ttf',
    'RobotoMonoNerdFontPropo-Regular.ttf',
)


def terminal_font(apply):
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    dest = data / 'fonts/fw16-roboto-mono'
    family_found = bool(shutil.which('fc-match')) and FONT_FAMILY in subprocess.check_output(
        ['fc-match', '--format', '%{family}', FONT_FAMILY], text=True).split(',')
    partial = dest.is_dir() and not all((dest / name).exists() for name in FONT_MARKERS)
    if family_found and not partial:
        return
    if not apply:
        print(f'Would install the {FONT_FAMILY} family for the current user.')
        return
    if not data.is_absolute():
        raise ValueError('XDG_DATA_HOME must be absolute.')
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(download('RobotoMono', Path(tmp))) as archive:
            dest.mkdir(parents=True, exist_ok=True)
            for name in sorted(archive.namelist()):
                if Path(name).name != name or not (name.endswith('.ttf') or name == 'LICENSE.txt'):
                    continue
                if not (dest / name).exists():
                    with (dest / name).open('xb') as out:
                        out.write(archive.read(name))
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


def verified_archive(url, digest, path, label):
    print(f'Downloading {url}', flush=True)
    with urllib.request.urlopen(url, timeout=180) as response, \
            path.open('xb') as destination:
        shutil.copyfileobj(response, destination)
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            raise ValueError(f'{label} SHA-256 mismatch. Refusing build.')


def extract_archive(archive, destination, label):
    destination.mkdir()
    with tarfile.open(archive, 'r:gz') as tarball:
        tarball.extractall(destination, filter='data')
    roots = [path for path in destination.iterdir() if path.is_dir()]
    if len(roots) != 1:
        raise ValueError(f'Unexpected {label} source archive layout.')
    return roots[0]


def build_flameshot(directory):
    print('Downloading Flameshot 15.0.0 source', flush=True)
    archive = directory / 'flameshot.tar.gz'
    verified_archive(*FLAMESHOT_SOURCE, archive, 'Flameshot')
    source = extract_archive(archive, directory / 'flameshot-source', 'Flameshot')
    dependencies = {}
    for label, url, digest in FLAMESHOT_DEPENDENCIES:
        archive = directory / f'{label}.tar.gz'
        verified_archive(url, digest, archive, label)
        dependencies[label] = extract_archive(archive, directory / f'{label}-source', label)
    subprocess.run(['patch', '-p1', '-i', str(FLAMESHOT_PATCH)], cwd=source, check=True)
    build = directory / 'build'
    subprocess.run([
        'cmake', '-S', str(source), '-B', str(build),
        '-DCMAKE_BUILD_TYPE=Release',
        '-DCMAKE_INSTALL_PREFIX=/usr',
        '-DUSE_KDSINGLEAPPLICATION=ON',
        '-DUSE_BUNDLED_KDSINGLEAPPLICATION=ON',
        '-DFETCHCONTENT_FULLY_DISCONNECTED=ON',
        f'-DFETCHCONTENT_SOURCE_DIR_QTCOLORWIDGETS={dependencies["Qt-Color-Widgets"]}',
        f'-DFETCHCONTENT_SOURCE_DIR_KDSINGLEAPPLICATION={dependencies["KDSingleApplication"]}',
    ], check=True)
    subprocess.run([
        'cmake', '--build', str(build), '--parallel', str(os.cpu_count() or 2),
    ], check=True)
    stage = directory / 'stage'
    stage.mkdir()
    env = dict(os.environ, DESTDIR=str(stage))
    subprocess.run(['cmake', '--install', str(build), '--prefix', '/usr'], env=env, check=True)
    for path in (stage / 'usr/include', stage / 'usr/lib'):
        if path.is_dir():
            shutil.rmtree(path)
    package_root = directory / 'package'
    shutil.copytree(stage, package_root, dirs_exist_ok=True)
    control_dir = package_root / 'DEBIAN'
    control_dir.mkdir()
    installed_size = sum(path.stat().st_size for path in package_root.rglob('*') if path.is_file())
    control = (
        'Package: flameshot\n'
        f'Version: {FLAMESHOT_VERSION}\n'
        'Section: graphics\n'
        'Priority: optional\n'
        f'Installed-Size: {(installed_size + 1023) // 1024}\n'
        'Architecture: amd64\n'
        f'Depends: {FLAMESHOT_DEPENDS}\n'
        'Recommends: xdg-desktop-portal-gtk | xdg-desktop-portal-gnome | '
        'xdg-desktop-portal-kde | xdg-desktop-portal-wlr, grim\n'
        'Suggests: ca-certificates, openssl, qt6-image-formats-plugins\n'
        'Maintainer: FW16 Service Pack <fw16-service-pack@localhost>\n'
        'Description: Powerful yet simple-to-use screenshot software\n'
        ' Flameshot is a screenshot tool with annotations and Wayland support.\n'
        ' This build includes the pinned fw16-service-pack pin zoom rendering patch.\n'
        'Homepage: https://flameshot.org/\n'
    )
    (control_dir / 'control').write_text(control)
    control_dir.chmod(0o755)
    (control_dir / 'control').chmod(0o644)
    package = directory / 'flameshot.deb'
    subprocess.run([
        'dpkg-deb', '--root-owner-group', '--build', str(package_root), str(package),
    ], check=True)
    return package


def flameshot(apply):
    current = package_version('flameshot')
    if current and version_at_least(current, FLAMESHOT_VERSION):
        return
    if platform.machine() != 'x86_64':
        raise ValueError('The pinned Flameshot build requires x86-64.')
    if platform.freedesktop_os_release().get('VERSION_CODENAME') != 'resolute':
        raise ValueError('The pinned Flameshot build targets Ubuntu 26.04.')
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    local = data / 'fw16-service-pack/packages/flameshot.deb'
    if not apply and not local.is_file():
        print(f'Would build Flameshot {FLAMESHOT_VERSION} from '
              f'{FLAMESHOT_SOURCE[0]} with the pin zoom patch')
        return
    with tempfile.TemporaryDirectory(prefix='fw16-flameshot-', dir='/tmp') as tmp:
        directory = Path(tmp)
        if local.is_file():
            if not local.is_absolute():
                raise ValueError('XDG_DATA_HOME must be absolute.')
            print(f'Using local vendor package {local}')
            package = directory / 'flameshot.deb'
            shutil.copyfile(local, package)
            built = False
        else:
            package = build_flameshot(directory)
            built = True
        if subprocess.check_output(
                ['dpkg-deb', '-f', package, 'Package'], text=True).strip() != 'flameshot':
            raise ValueError(f'Unexpected package at {package}')
        if built and subprocess.check_output(
                ['dpkg-deb', '-f', package, 'Version'], text=True).strip() != FLAMESHOT_VERSION:
            raise ValueError(f'Unexpected Flameshot version at {package}')
        package.chmod(0o644)
        directory.chmod(0o711)
        apt([str(package)], apply)


def global_menu(apply):
    if shutil.which('global-menu') or installed('global-menu'):
        return
    url, archive_digest = GLOBAL_MENU
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    local = data / 'fw16-service-pack/packages/global-menu.deb'
    if not apply and not local.is_file():
        print(f'Would build and install global-menu {GLOBAL_MENU_VERSION} from {url}')
        return
    with tempfile.TemporaryDirectory(prefix='fw16-apt-', dir='/tmp') as tmp:
        directory = Path(tmp)
        if local.is_file():
            if not local.is_absolute():
                raise ValueError('XDG_DATA_HOME must be absolute.')
            print(f'Using local vendor package {local}')
            package = directory / 'global-menu.deb'
            shutil.copyfile(local, package)
            built = False
        else:
            print(f'Downloading {url}', flush=True)
            archive = directory / 'orbit-global-menu.tar.gz'
            with urllib.request.urlopen(url, timeout=60) as response, \
                    archive.open('xb') as destination:
                shutil.copyfileobj(response, destination)
            with archive.open('rb') as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != archive_digest:
                    raise ValueError('global-menu source archive SHA-256 mismatch. Refusing build.')
            extracted = directory / 'source'
            extracted.mkdir()
            with tarfile.open(archive) as tarball:
                tarball.extractall(extracted, filter='data')
            roots = [path for path in extracted.iterdir() if path.is_dir()]
            if len(roots) != 1:
                raise ValueError('Unexpected global-menu source archive layout.')
            subprocess.run(['make', 'build'], cwd=roots[0], check=True)
            built_deb = roots[0] / f'global-menu_{GLOBAL_MENU_VERSION}_all.deb'
            if not built_deb.is_file():
                raise ValueError(f'global-menu build did not produce {built_deb.name}.')
            package = directory / 'global-menu.deb'
            shutil.copyfile(built_deb, package)
            built = True
        if subprocess.check_output(
                ['dpkg-deb', '-f', package, 'Package'], text=True).strip() != 'global-menu':
            raise ValueError(f'Unexpected package at {package}')
        if built and subprocess.check_output(
                ['dpkg-deb', '-f', package, 'Version'], text=True).strip() != GLOBAL_MENU_VERSION:
            raise ValueError(f'Unexpected global-menu version at {package}')
        package.chmod(0o644)
        directory.chmod(0o711)
        apt([str(package)], apply, recommends=False)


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
