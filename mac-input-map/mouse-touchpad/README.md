# Mouse and touchpad

GNOME manages the desktop mouse and touchpad preferences through dconf. The [snapshot](gnome-peripherals.ini) captures pointer speed, scrolling, tap-to-click, and click behavior.

## Touchpad gestures

| Type | Action | Linux combo | Mac combo |
| --- | --- | --- | --- |
| Pointer | Primary click | One-finger tap | TBD |
| Navigation | Natural scrolling | Two-finger swipe | TBD |
| Workspaces | Open Activities / Mission Control | Three-finger swipe up | Three-finger swipe up |
| Workspaces | Switch workspaces / Spaces | Three-finger swipe left / right | Three-finger swipe left / right |
| Windows | Show the current app’s windows, then browse apps | TBD | Three-finger swipe down, then three-finger swipe left / right |

## Logitech mouse gestures — OpenLogi and Logi Options+

| Type | Action | Linux combo | Mac combo |
| --- | --- | --- | --- |
| Workspaces | Open Activities / Mission Control | Hold the MX Master 3S gesture button and move up | Logi Options+ Mission Control gesture. Direction TBD |
| Workspaces | Switch to the workspace on the left | Hold the gesture button and move right | TBD |
| Workspaces | Switch to the workspace on the right | Hold the gesture button and move left | TBD |
| Launcher | Open Actions Ring | Hold the gesture button and move down | TBD |

[OpenLogi in Linux workstation tools](../../workstation-toolset/openlogi) has further Logitech-specific tweaks, including mouse DPI, scrolling, and button actions.

## Restore GNOME settings

From the repository root, run this as your logged-in GNOME user.

```bash
dconf load /org/gnome/desktop/peripherals/ < mac-input-map/mouse-touchpad/gnome-peripherals.ini
```
