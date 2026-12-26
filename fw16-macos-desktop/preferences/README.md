# GNOME preferences and extensions

Current GNOME Shell preferences captured from the Framework 16 desktop on 2026-12-25. The [dconf snapshot](gnome-3-tweaks.ini) does not touch ArcMenu, Dash to Dock, themes, or the keyboard shortcuts owned by [the macOS-style desktop](../README.md).

| Area | Current setting |
| --- | --- |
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

The [extension snapshot](gnome-extensions.ini) records the current enable/disable lists and the dconf settings for ArcMenu, Dash in Panel, Dash to Dock, Desktop Icons NG (Ding), Hibernate Status Button, and Tiling Assistant. The installer preserves the current Vitals activation state.

User-enabled extensions:

- `arcmenu@arcmenu.com`
- `hibernate-status@dromi` (preserved only if active, version 42 is incompatible with GNOME 50)
- `extension-list@tu.berry`
- `xremap@k0kubun.com`
- `ding@rastersoft.com`
- `ubuntu-dock@ubuntu.com`
- `tiling-assistant@ubuntu.com`
- `mission-ws@geraldhofbauer.net`

Disabled extension:

- `dash-in-panel@fthx`

The extensions themselves are not vendored in this repository. The service pack requests missing user extensions through GNOME Shell. For manual setup, use Extension Manager or extensions.gnome.org. Dash in Panel is optional and disabled. The Ubuntu session ships the remaining extensions by default.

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
