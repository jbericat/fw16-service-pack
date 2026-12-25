"""Render the desktop preset while preserving the power module's extension state."""
from pathlib import Path
import subprocess


def render(snapshot):
    for line in snapshot.splitlines():
        key, _, value = line.partition('=')
        if key in ('enabled-extensions', 'disabled-extensions'):
            current = subprocess.check_output(['gsettings', 'get', 'org.gnome.shell', key], text=True)
            if "'Vitals@CoreCoding.com'" in current:
                line = key + "=['Vitals@CoreCoding.com', " + value[1:]
        yield line


if __name__ == '__main__':
    source = Path(__file__).with_name('gnome-extensions.ini')
    print('\n'.join(render(source.read_text())))
