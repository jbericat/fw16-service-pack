# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the desktop preset while preserving the power module's extension state."""
from pathlib import Path
import subprocess


def render(snapshot):
    # The archived Hibernate Status Button 42 supports GNOME 45–48.
    # Preserve a working installation, but never activate an incompatible build.
    active = subprocess.check_output(['gnome-extensions', 'list', '--active'], text=True).splitlines()
    for line in snapshot.splitlines():
        key, _, value = line.partition('=')
        if key in ('enabled-extensions', 'disabled-extensions'):
            if key == 'enabled-extensions' and 'hibernate-status@dromi' not in active:
                value = value.replace("'hibernate-status@dromi', ", '')
                line = key + '=' + value
            current = subprocess.check_output(['gsettings', 'get', 'org.gnome.shell', key], text=True)
            if "'Vitals@CoreCoding.com'" in current:
                line = key + "=['Vitals@CoreCoding.com', " + value[1:]
        yield line


if __name__ == '__main__':
    source = Path(__file__).with_name('gnome-extensions.ini')
    print('\n'.join(render(source.read_text())))
