# Framework 16 macOS-style GNOME desktop

**Alt+Space opens the ArcMenu Runner** for Spotlight-style search. GNOME's window-menu binding is disabled to free up the shortcut. Ctrl+Super+Left and Ctrl+Super+Right switch workspaces and support the gestures recorded in [OpenLogi](../openlogi/). Shift+Super+A opens the GNOME overview. Ctrl+Super is reserved for workspace chords. The old Ctrl+Super ArcMenu binding fired on press and intercepted the arrow shortcuts. Tapping and releasing Left Super opens ArcMenu. The OpenLogi Mission Control gesture sends Shift+Super+A to keep opening Activities.

The [settings snapshot](gnome-desktop.ini) also captures the bottom Ubuntu Dock, dark Yaru theme preferences, and the terminal, lock-screen, and Settings shortcuts. Ubuntu Dock uses the Dash to Dock settings path.

## Apply with Ansible

[The workstation playbook](../ansible/workstation.yml) carries forward the local deployment approach from the old Ubuntu/Xfce playbook. It starts with GNOME preferences and ArcMenu. Install ArcMenu first, then run this from the repository root in your logged-in GNOME session as your desktop user.

```bash
ansible-playbook ansible/workstation.yml
```

The playbook loads the same preferences as the manual restore below and enables ArcMenu. The playbook registers Super+Alt+V for CopyQ. It also registers Ctrl+Super+X for Flameshot. The launcher uses `flameshot gui` so Pin, Copy, and Save remain available.

The playbook also registers Super+Alt+Space to open Thunar. Use `--tags thunar` to apply just that launcher shortcut. The existing GNOME custom shortcuts stay registered.

## Restore manually

Install or enable ArcMenu and Ubuntu Dock. Review the snapshot, then load it as your desktop user. The listed keys replace any existing values for those keys.

```bash
dconf load /org/gnome/ < fw16-macos-desktop/gnome-desktop.ini
```

Open GNOME Settings to recreate these two app shortcuts with the matching apps installed.

| Shortcut | Command |
| --- | --- |
| Ctrl+Super+X | `flameshot gui` (set the screenshot folder in Flameshot preferences) |
| Super+Alt+V | `copyq show` |

Test Alt+Space, workspace switching from the keyboard and mouse, and the dock on your monitor layout. The [Mac keyboard map](../mac-kbmap/) and [GNOME pointer settings](../openlogi/) are tracked in their own components.
