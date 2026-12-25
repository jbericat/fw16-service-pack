# OpenLogi and GNOME pointer settings

This setup recovers the Mac-style mouse gestures and Framework touchpad preferences from the Framework 16.

- [OpenLogi profile](profile.json) records the settings from OpenLogi 0.9.0. The MX Master 3S uses 1700 DPI, smooth and momentum scrolling, and thumb-button motions for Mission Control, the Actions Ring, and workspace switching. The MX Keys Mini for Mac was paired and has no custom bindings in the recovered profile.
- [GNOME peripheral settings](gnome-peripherals.ini) records the pointer preferences for the mouse and built-in touchpad. GNOME handles the touchpad. Its natural scrolling, tap-to-click, and two-finger scrolling were enabled.

On GNOME, OpenLogi’s native Mission Control action sends a bare Super tap. The up gesture uses a custom Shift+Super+A chord because Super release opens ArcMenu.

## Restore

Install [OpenLogi](https://github.com/AprilNEA/OpenLogi), pair the devices, then reproduce the settings and gesture bindings from the JSON snapshot in OpenLogi. The snapshot uses model names and omits receiver and device identifiers. It serves as a reference for reapplying settings after pairing. Check that the OpenLogi user agent starts at login, then test the mouse gestures in GNOME.

Review the GNOME settings and apply them as your desktop user. The included file covers the listed mouse and touchpad preferences.

```bash
dconf load /org/gnome/desktop/peripherals/ < openlogi/gnome-peripherals.ini
```
