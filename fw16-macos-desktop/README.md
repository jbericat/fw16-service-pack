# macOS-style GNOME desktop

**Alt+Space opens the ArcMenu Runner** for Spotlight-style search. GNOME's window-menu binding is disabled to free up the shortcut. Ctrl+Super+Left and Ctrl+Super+Right switch workspaces and support the gestures recorded in [OpenLogi](../workstation-toolset/openlogi). Shift+Super+A opens the GNOME overview. Ctrl+Super is reserved for workspace chords. The old Ctrl+Super ArcMenu binding fired on press and intercepted the arrow shortcuts. Tapping and releasing Left Super opens ArcMenu. The OpenLogi Mission Control gesture sends Shift+Super+A to keep opening Activities. GNOME 50 has no native independent workspaces per display; the desktop preset keeps workspaces on the primary display only so the Framework display switches while the external display stays put.

The [settings snapshot](gnome-desktop.ini) also captures the bottom Ubuntu Dock, the dark color scheme, the Yaru cursor, and the terminal, lock-screen, and Settings shortcuts. Ubuntu Dock uses the Dash to Dock settings path.

The **WhiteSur theme and icons** feature installs the pinned WhiteSur-Dark GTK/Shell theme and WhiteSur-dark icons, links GTK4/libadwaita to the theme, enables the User Themes extension, and applies the [theme preferences](theme/preferences.ini). It replaces Yaru as the desktop baseline while keeping the cursor on Yaru, and can be removed with `bash install.sh --uninstall theme --apply`; see [the theme guide](theme/README.md) for pins, build dependencies and rollback. Log out and back in after the first install if the Shell theme or GTK4 apps do not refresh.

The **Global application menu** feature installs [Orbit Global Menu](https://extensions.gnome.org/extension/11414/global-menu/) (`global-menu@unmade.space`), its companion `global-menu` daemon (version 1.2.0, built from pinned source), and `appmenu-gtk3-module`. It shows the focused application's menus in the top bar from the app's exported D-Bus menu when available, including GTK 3 menubars handed over by `appmenu-gtk3-module`, and falls back to shortcut-based menus otherwise. While the daemon runs, GTK 3 apps hide their in-window menubar instead of showing the menu twice; if the daemon stops, the menubar returns. Apps that still duplicate can be switched off under **Orbit → Preferences → Applications**. The **Top bar on all monitors** feature installs [Multi Monitor Bar](https://extensions.gnome.org/extension/8773/multi-monitor-bar) (`multi-monitors-bar@frederykabryan`), which adds a top bar to secondary monitors and can mirror panel indicators, including Orbit's global menu. Both extensions are requested through GNOME Shell when missing; log out and back in after their first installation so the session loads the extensions and GTK module environment. Configure per-monitor panels and icons under **Extensions → Multi Monitor Bar → Preferences → Panels by monitor**. The installer disables Multi Monitor Bar's **Force workspaces on all displays** option so it does not override the primary-only workspace behavior; enable that option if you prefer lockstep workspaces across displays. Orbit's default menu-search shortcut is `Super+Alt+Space`, which this desktop preset also uses for Thunar; change or clear Orbit's search shortcut in its preferences if both features are selected.

Flameshot 15 asks which monitor to capture on multi-display layouts. The bundled `flameshot-pin@fw16-service-pack` extension marks `flameshot-pin` windows as always on top and visible on all workspaces under GNOME Wayland and reasserts both after moving a pin between monitors or workspaces. The installer copies it to `~/.local/share/gnome-shell/extensions/`; log out and back in once to load it.

## Install the full desktop

Review the [preferences and extensions](preferences/README.md) first. They include the top bar, window behavior, fonts, and enabled and disabled extension lists. Confirm missing extensions in the GNOME dialogs when you run `bash install.sh fw16-macos-desktop --apply` from the repository root to back up GNOME and apply both parts.

## Apply with Ansible

[The workstation playbook](../ansible/workstation.yml) carries forward the local deployment approach from the old Ubuntu/Xfce playbook. It starts with GNOME preferences and ArcMenu. Install ArcMenu first, then run this from the repository root in your logged-in GNOME session as your desktop user.

```bash
ansible-playbook ansible/workstation.yml --tags gnome,gnome-3-tweaks
```

Use `--tags gnome` for the desktop and shortcuts alone or `--tags gnome-3-tweaks` for preferences and extensions alone. The playbook registers Super+Alt+V for CopyQ. It also registers Ctrl+Super+X for Flameshot. The launcher uses `flameshot gui` so monitor selection, Pin, Copy, and Save remain available. The installer owns the bundled pin-window extension; copy it manually if you apply the playbook without the installer.

The playbook also registers Super+Alt+Space to open Thunar. Use `--tags thunar` to apply just that launcher shortcut. The existing GNOME custom shortcuts stay registered.

The **Thunar** feature also applies the saved [Thunar preferences](thunar/preferences.xml) through `xfconf-query`: toolbar button order and visibility (including the menu button), hidden menubar, details view, hidden files, date style, status-bar fields, sidebar, sorting and image preview. Window geometry, column widths and separator positions stay local. The saved toolbar includes the `Open Terminal Here` custom action; that button appears only where the matching Thunar custom action exists in `~/.config/Thunar/uca.xml`. It also makes Thunar the `inode/directory` handler, registers Thunar for `org.freedesktop.FileManager1`, and sets `org.freedesktop.impl.portal.FileChooser=gtk` in `~/.config/xdg-desktop-portal/portals.conf` so portal file choosers no longer launch Nautilus 50. Reapply with `bash install.sh thunar --apply`; existing Thunar windows keep their current settings until reopened, and a portal restart or new login may be needed for file dialogs.

## Restore manually

For the full desktop, also follow the [preference restore steps](preferences/README.md#apply).

Install or enable ArcMenu and Ubuntu Dock. Review the snapshot, then load it as your desktop user. The listed keys replace any existing values for those keys.

```bash
dconf load /org/gnome/ < fw16-macos-desktop/gnome-desktop.ini
```

Open GNOME Settings to recreate these two app shortcuts with the matching apps installed.

| Shortcut | Command |
| --- | --- |
| Ctrl+Super+X | `flameshot gui` (set the screenshot folder in Flameshot preferences) |
| Super+Alt+V | `copyq show` |

Test Alt+Space, workspace switching from the keyboard and mouse, and the dock on your monitor layout. The [macOS-style input map](../mac-input-map/README.md) covers the keyboard shortcuts and GNOME pointer settings.
