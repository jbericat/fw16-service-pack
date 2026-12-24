# Framework 16 macOS-style GNOME desktop

**Alt+Space opens the ArcMenu Runner** for Spotlight-style search. GNOME's window-menu binding is disabled to free up the shortcut. Ctrl+Super+Left and Ctrl+Super+Right switch workspaces and support the gestures recorded in [OpenLogi](../openlogi/). Shift+Super+A opens the GNOME overview.

The [settings snapshot](gnome-desktop.ini) also captures the bottom Ubuntu Dock, dark Yaru theme preferences, and the terminal, lock-screen, and Settings shortcuts. Ubuntu Dock uses the Dash to Dock settings path.

## Restore

Install or enable ArcMenu and Ubuntu Dock. Review the snapshot, then load it as your desktop user. The listed keys replace any existing values for those keys.

```bash
dconf load /org/gnome/ < fw16-macos-desktop/gnome-desktop.ini
```

Open GNOME Settings to recreate these two app shortcuts with the matching apps installed.

| Shortcut | Command |
| --- | --- |
| Ctrl+Super+X | `flameshot gui --path ~/Pictures/Screenshots` (use an absolute path for your account in GNOME Settings) |
| Ctrl+Super+V | `copyq show` |

Test Alt+Space, workspace switching from the keyboard and mouse, and the dock on your monitor layout. The [Mac keyboard map](../mac-kbmap/) and [GNOME pointer settings](../openlogi/) are tracked in their own components.
