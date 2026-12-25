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

From a GNOME desktop terminal, run the installer as your regular user. The interactive checklist uses `whiptail` and asks you to review the selection before applying it.

```bash
./install.sh
./install.sh --all                  # Preview every installable default
./install.sh fw16-power-mgmt        # Preview one module
./install.sh fw16-power-mgmt --apply
```

| Module | What the installer applies |
| --- | --- |
| Framework 16 power management | GNOME idle dimming and the power snapshot command |
| Keyboard backlight | The idle lighting user service. Requires working `qmk_hid`. |
| Mac input map | Existing Ansible terminal tasks and GNOME pointer settings. Requires Ansible, xremap, Ghostty, and VS Code configuration. |
| macOS-style GNOME desktop | Existing Ansible desktop tasks. Requires Ansible and ArcMenu. |
| GNOME 3 tweaks | The GNOME and extension snapshots. Install the extensions you use, including Mission WS for workspace reordering. |
| LUKS Num Lock | [Manual setup](docs/setup.md#luks-num-lock) because this module changes the boot image. |

`--all --apply` applies all five automatic selections. Review the [setup notes](docs/setup.md) for early boot and shutdown helpers. Power-profile automation, hibernate policy, and resume workarounds need machine-specific review and are covered in the [power-management guide](fw16-power-mgmt/README.md).

The checklist uses the [whiptail CLI](https://manpages.debian.org/testing/whiptail/whiptail.1.en.html) and delegates desktop changes to the existing tools. [Ratatui](https://ratatui.rs/) is an option if the installer grows to need richer navigation or persistent status.

## Public release

The goal is to share this service pack publicly with the Framework community. Before publishing, review the repository and Git history for machine-specific assumptions and private data, choose a license, and validate installation and recovery on a fresh supported system. Expand installer coverage as the boot and resume components become portable and can be verified on additional hardware.
