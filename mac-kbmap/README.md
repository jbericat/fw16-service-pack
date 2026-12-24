# Mac keyboard map

The Framework Laptop 16 ANSI keyboard has four keys to the left of Space. The current hardware keymap swaps **Fn and Ctrl** to match Mac muscle memory. The two physical keys have swapped **Dymo labels** so the legends match what the keys do.

## Installed modules

| Module | USB ID | Reported firmware |
| --- | --- | --- |
| Framework Laptop 16 ANSI keyboard | `32ac:0012` | 0.31 |
| Framework Laptop 16 numpad | `32ac:0014` | 0.31 |

The Fn/Ctrl swap is part of the keyboard's device-side mapping. Linux shortcut remapping is a separate layer. The Linux goal is for the key used as Command to trigger copy and paste in desktop apps and terminals, with Ctrl+C still available to interrupt terminal commands.

## Back up and verify the live layout

1. Open the [Framework keyboard configurator](https://keyboard.frame.work/) and grant access to the ANSI keyboard.
2. Use **Save Current Layouts** to export the current keyboard layout. Repeat for the numpad.
3. Compare the exports with the [recovered backups](layout-backups/). The JSON device name and vendor/product ID take precedence over the filename.
4. Verify the Fn/Ctrl swap on the laptop before designating a snapshot as the current layout.

The backup folder contains eight historical VIA JSON snapshots. The current live layouts still need exporting and comparing. Save the layout as JSON for keymap recovery. A firmware image is only needed if the module itself needs reflashing.

## Linux shortcut history

The two keyd configurations were recovered from this laptop. The [Wayland xremap notes](xremap-wayland-notes.md) came from the legacy workstation project. The running xremap service currently uses `~/.config/xremap/config.yml`, which maps Left Alt+C/V to Ctrl+C/V. Ghostty and VS Code's integrated terminal need clipboard handling that preserves Ctrl+C as an interrupt. That behavior still needs validation.
