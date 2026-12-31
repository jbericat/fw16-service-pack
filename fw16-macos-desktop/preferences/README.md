# GNOME preferences and extensions

Current GNOME Shell preferences captured from the Framework 16 desktop on 2026-12-25. The [dconf snapshot](gnome-3-tweaks.ini) does not touch ArcMenu, Dash to Dock, themes, or the keyboard shortcuts owned by [the macOS-style desktop](../README.md).

| Area | Current setting |
| --- | --- |
| Themes | WhiteSur-Dark GTK and Shell theme with WhiteSur-dark icons from the theme feature; dark scheme, blue accent and Yaru 24 px cursor |
| Top bar | 24-hour clock with date; weekday and seconds hidden; battery percentage visible |
| Desktop | Hot corners disabled |
| Calendar | Week numbers hidden |
| Windows | Minimize, maximize, and close on the right with the icon and menu buttons; double-click titlebar maximizes; click-to-focus |
| Edge tiling | Disabled |
| Notifications | Banners disabled; lock-screen notifications enabled |
| Search | External search providers allowed |
| Fonts | Slight hinting with RGBA antialiasing |
| Accessibility | Toolkit accessibility disabled |
| Files | Standard path bar; location entry hidden |

## Extensions

The extension features require GNOME Shell 50 or newer. The [extension snapshot](gnome-extensions.ini) records the current enable/disable lists and the dconf settings for ArcMenu, Dash in Panel, Dash to Dock, Desktop Icons NG (Ding), Hibernate Status Button, and Tiling Assistant. The installer preserves the current Vitals activation state.

User-enabled extensions:

- `arcmenu@arcmenu.com`
- `hibernate-status@dromi` (preserved only if active, version 42 is incompatible with GNOME 50)
- `extension-list@tu.berry`
- `xremap@k0kubun.com`
- `ding@rastersoft.com`
- `ubuntu-dock@ubuntu.com`
- `tiling-assistant@ubuntu.com`
- `mission-ws@geraldhofbauer.net`
- `flameshot-pin@fw16-service-pack` (bundled)
- `user-theme@gnome-shell-extensions.gcampax.github.com` (from `gnome-shell-extension-user-theme`)

Disabled extension:

- `dash-in-panel@fthx`

Except for the small bundled `flameshot-pin@fw16-service-pack` extension, extensions are not vendored in this repository. The bundled extension applies Always on Top and Visible on All Workspaces to Flameshot's `flameshot-pin` windows; GNOME Wayland ignores the Qt window flags by itself. It also watches workspace and monitor changes so moving a pin between displays or workspaces restores those states. The installer copies it to `~/.local/share/gnome-shell/extensions/` and adds it to the enabled list, so log out and back in once to load it. The service pack requests other missing user extensions through GNOME Shell. For manual setup, use Extension Manager or extensions.gnome.org. Dash in Panel is optional and disabled. The Ubuntu session ships the remaining extensions by default; the User Themes extension is installed from `gnome-shell-extension-user-theme` and enabled for the WhiteSur theme.

The optional **Global application menu** and **Top bar on all monitors** features install `global-menu@unmade.space` (Orbit Global Menu) and `multi-monitors-bar@frederykabryan` (Multi Monitor Bar) through GNOME Shell when selected. The global-menu feature also builds and installs Orbit's `global-menu` companion daemon from pinned source, along with `appmenu-gtk3-module`, so GTK 3 apps move their in-window menubar to the panel while the daemon runs. Neither extension is part of the snapshot extension lists above; the installer enables each selected feature after restoring the snapshot and restarts Orbit if it was already enabled so the daemon starts. Log out and back in after their first installation for the extensions and the GTK module environment. Multi Monitor Bar mirrors panel indicators, including Orbit's menu buttons, to secondary monitors by default and can be adjusted under its preferences. The installer also disables its **Force workspaces on all displays** option and keeps GNOME workspaces on the primary display only, since GNOME 50 has no independent workspaces per monitor.

The **WhiteSur theme and icons** feature installs the pinned WhiteSur-Dark GTK/Shell theme and WhiteSur-dark icons, manages the GTK4 theme links and dark preference, enables the User Themes extension, and applies the [theme preferences](../theme/preferences.ini). See [the theme guide](../theme/README.md) for the pins, installed paths, and uninstall steps.

[Mission WS](https://extensions.gnome.org/extension/10320/mission-ws/) is required to reorder whole workspaces in the native Activities thumbnail strip. Approve the installation dialog or install it before applying the snapshot manually. Hover a workspace thumbnail and drag its top-left handle. Version 0.4.1 was verified on GNOME Shell 50.1.

## Apply

Install `gnome-tweaks` if you want the graphical editor, then apply the preset from the repository root as your desktop user:

```bash
fw16-macos-desktop/preferences/apply.sh
```

The script dumps the current `/org/gnome/` settings to `~/.config/fw16-gnome-3-tweaks-backup-<timestamp>.ini` before loading both snapshots. Some settings, especially fonts, window buttons, and extension changes, need a log out and back in to appear everywhere. To apply manually:

```bash
dconf load /org/gnome/ < fw16-macos-desktop/preferences/gnome-3-tweaks.ini
python3 fw16-macos-desktop/preferences/extension-snapshot.py | dconf load /org/gnome/
```

To restore a backup, load it the same way:

```bash
dconf load /org/gnome/ < ~/.config/fw16-gnome-3-tweaks-backup-<timestamp>.ini
```

## Apply with Ansible

The preset is also available as a tagged task in [the workstation playbook](../../ansible/workstation.yml):

```bash
ansible-playbook ansible/workstation.yml --tags gnome-3-tweaks
```

The playbook does not require ArcMenu for this tag. Review [the setup notes](../../docs/setup.md#macos-style-gnome-desktop) before applying.
