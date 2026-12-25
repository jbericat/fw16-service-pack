# Framework 16 Service Pack

A modular collection of Linux services, hardware workarounds, and optional desktop presets for the Framework Laptop 16. The reference machine is a Framework Laptop 16 with an AMD Ryzen 7040 Series processor running Ubuntu 26.04 LTS and GNOME. The modules can be used independently.

| Module | What it provides |
| --- | --- |
| [Framework 16 power management](fw16-power-mgmt/README.md) | Power profiles, display brightness and idle dimming, suspend and hibernate policy, resume hooks, and battery diagnostics |
| [Keyboard backlight](kb-backlight/) | Keyboard and numpad lighting with idle breathing and shutoff, plus boot and shutdown helpers |
| [Mac input map](mac-input-map/README.md) | Mac-style keyboard shortcuts, keyboard layout references, and GNOME pointer settings |
| [LUKS Num Lock](docs/setup.md#luks-num-lock) | Turns on Num Lock at the early boot unlock prompt on systems using initramfs-tools |
| [macOS-style GNOME desktop](fw16-macos-desktop/README.md) | Spotlight-style search, workspace shortcuts, and dock preferences |
| [GNOME 3 tweaks](gnome-3-tweaks/README.md) | GNOME Shell preferences and extension configuration, including native workspace thumbnail reordering |

## Setup

Start with the module guide and the [setup notes](docs/setup.md). The guides distinguish the laptop's recovered configuration from settings that need review for a new machine.

## Public release

The goal is to share this service pack publicly with the Framework community. Before publishing, review the repository and Git history for machine-specific assumptions and private data, choose a license, and validate installation and recovery on a fresh supported system. The installer should let users select individual modules or install all supported defaults.
