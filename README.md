# Framework 16 Service Pack

Get more out of your Framework Laptop 16 on Linux. Choose how the display and keyboard respond to inactivity, tune your GNOME desktop, or bring familiar macOS shortcuts to Linux. You can install one feature group at a time and keep the rest of your setup.

**v1 · Reference system** — Framework Laptop 16 (AMD Ryzen 7040 Series), Ubuntu 26.04 LTS, GNOME on Wayland. The installer checks for a Framework Laptop 16 and a running GNOME session. Other hardware configurations still need community testing.

[Modules](#modules) · [Installation](#installation) · [Verification and recovery](#verification-and-recovery) · [Contributing](#contributing) · [Changelog](#changelog)

## Modules

Choose a module in the installer to apply its **Included** features together. **Manual** features have separate setup steps. **Reference** links open layout backups or shortcut guides.

| Module | Feature | What it does | Setup |
| --- | --- | --- | --- |
| **[Power management](fw16-power-mgmt/README.md)** | [Idle dimming](fw16-power-mgmt/display-idle-dim/) | Dims after 30 seconds in balanced or power-saver mode and brightens on activity. | Included |
| | [Power diagnostics](fw16-power-mgmt/power-diagnostics/) | Captures battery status, power profile, brightness, and process activity with `power-ai-snapshot`. | Included |
| | [Vitals](fw16-power-mgmt/README.md#vitals) | Shows battery watts, CPU speed and usage, memory use, and Wi-Fi quality in the top bar. | GNOME desktop preset |
| | [AC and battery profiles](fw16-power-mgmt/power-profiles/) | Uses performance on AC, balanced on battery, and power saver at 25% or below. Sets brightness to 100%, 60%, or 40% respectively. | Manual |
| | [Boot brightness](fw16-power-mgmt/power-profiles/fw16-screen-brightness-100) | Sets the internal display to full brightness at startup. | Manual |
| | [Lid and sleep policy](fw16-power-mgmt/sleep/) | Suspends on lid close and hibernates after two hours, including on AC. | Manual |
| | [Display recovery](fw16-power-mgmt/display-recovery/) | Switches the panel to 60 Hz and back to 165 Hz VRR after hibernate. | Manual |
| | [Wi-Fi recovery](fw16-power-mgmt/hibernate-wifi/) | Turns Wi-Fi off before hibernation and back on after resume. | Manual |
| **[Keyboard backlight](docs/setup.md#keyboard-backlight)** | [Idle lighting](kb-backlight/fw16-backlight-idle) | Keyboard and numpad start breathing after 10 idle seconds, go dark about 20 seconds later, and relight on activity. | Included |
| | [Boot sync](kb-backlight/fw16-backlight-sync) | Sets both modules to the same brightness at startup. | Manual |
| | [Reboot and shutdown](kb-backlight/fw16-before-bootloader) | Restores steady, full lighting before reboot or power-off for the next boot. | Manual |
| **[macOS-style input map](mac-input-map/README.md)** | [GNOME apps and xremap](mac-input-map/keyboard/config/xremap.yml.j2) | Uses Left Alt in the Command position for copy, paste, cut, undo, select all, and save. | Included |
| | [Bash and Readline](mac-input-map/keyboard/config/readline.inputrc) | Searches history by typed prefix and moves or deletes by word or space-delimited chunk. | Included |
| | [Ghostty](mac-input-map/keyboard/config/ghostty.keybinds) | Copies and pastes, switches tabs, splits panes, and moves focus in four directions. | Included |
| | [VS Code](mac-input-map/keyboard/config/vscode.keybindings.jsonc) | Maps editor and terminal clipboard actions, terminal switching, splits, and command-line navigation. | Included |
| | Thunar | Switches tabs with **Left Alt+←/→**. | Included |
| | Firefox and Chrome | Keeps browser tab shortcuts and maps **Left Alt+U** to underline in editors such as Google Docs and Microsoft 365. | Included |
| | [Mouse and touchpad](mac-input-map/mouse-touchpad/README.md) | Sets pointer speed, acceleration, scroll direction, tap-to-click, and two-finger scrolling. | Included |
| | [Keyboard and numpad layouts](mac-input-map/keyboard/layout-backups/) | Provides VIA backups for comparing physical layouts and firmware layers. | Reference |
| | [Linux and macOS shortcuts](mac-input-map/keyboard/README.md) | Compares target shortcuts across apps, including Finder, iTerm2, and Office. | Reference |
| **[macOS-style GNOME desktop](fw16-macos-desktop/README.md)** | ArcMenu and search | Tap **Left Super** for the menu or **Alt+Space** for search. | Included |
| | Activities and workspaces | Switch with **Ctrl+Super+←/→** and drag whole workspace thumbnails with Mission WS. | Included |
| | App launchers | Adds shortcuts for Thunar, CopyQ, Flameshot, Terminal, and Settings. | Included |
| | Dock and appearance | Places the dock at the bottom, applies dark Yaru, and sets a 24 px cursor. | Included |
| | [Desktop preferences](fw16-macos-desktop/preferences/README.md) | Configures window controls, tiling, notifications, fonts, the top bar, and Files. | Included |
| | [GNOME extensions](fw16-macos-desktop/preferences/README.md#extensions) | Restores extension lists and preferences, including the Vitals indicators. | Included |
| **[LUKS Num Keypad](docs/setup.md#luks-num-keypad)** | [Boot image](luks-numlock/hooks/) | Includes `setleds` in the initramfs. | Manual |
| | [Disk unlock](luks-numlock/init-premount/) | Turns on Num Lock before the encrypted disk prompts for a passphrase. | Manual |

## Installation

### 1. Get the service pack

Clone the repository using the URL from the **Code** menu, or extract the source archive. Open a terminal in the folder containing `install.sh`. Run the installer as your **regular desktop user** so it configures your GNOME session.

On Ubuntu, install the checklist and desktop tools if needed.

```bash
sudo apt install whiptail dconf-cli
bash install.sh --help
```

### 2. Check prerequisites

For a first run, try **Power management**. The installer checks dependencies when you apply your selection.

- **Power management** requires `powerprofilesctl`, `upower`, `gdbus`, and `gsettings`. Enable GNOME idle dimming for the dimmer to work. Review the [power guide](fw16-power-mgmt/README.md) for account, panel, and hibernation requirements before installing the manual components.
- **Keyboard backlight** requires `qmk_hid -l` to detect the input modules as your desktop user.
- **macOS-style input map** requires `ansible-playbook`, a GNOME-compatible `~/.local/bin/xremap` executable, `~/.config/ghostty/config.ghostty`, and `~/.config/Code/User/`.
- **macOS-style GNOME desktop** requires `ansible-playbook`, ArcMenu, and Mission WS. Install optional apps and extensions separately. Review the [extension lists](fw16-macos-desktop/preferences/README.md#extensions) before applying the preset because it replaces your enabled and disabled lists.
- **LUKS Num Keypad** requires `initramfs-tools` and `setleds`. Have a recovery method available before [rebuilding the boot image](docs/setup.md#luks-num-keypad).

### 3. Review and apply

```bash
bash install.sh
```

Press **Space** to select modules and **Enter** to review them. Choose **Yes** to apply. **Select all** includes the four automated modules. Boot, hibernation, and hardware-specific recovery steps are manual.

You can also use module names at the command line. A preview lists the selected changes. Adding `--apply` runs them immediately.

```bash
# Preview a single module
bash install.sh fw16-power-mgmt

# Install two modules together
bash install.sh fw16-power-mgmt kb-backlight --apply

# Preview all automated selections, then apply them
bash install.sh --all
bash install.sh --all --apply
```

## Verification and recovery

For lighting and dimming, check the service you installed. The installer enables each selected service at login. Look for both `enabled` and `active (running)`.

```bash
systemctl --user status fw16-display-idle-dim.service
systemctl --user status fw16-backlight-idle.service
```

To stop a service and disable it at login, use its unit name. For example, to turn off idle dimming run `systemctl --user disable --now fw16-display-idle-dim.service`.

The installer prints the GNOME backup path before applying the macOS-style input map or desktop. The default backup directory is `~/.local/state/fw16-service-pack/`.

```bash
# Substitute the backup path printed during installation
dconf load /org/gnome/ < /path/to/backup.ini
```

Loading a backup restores the keys it contains. Newly added keys and application configuration files need separate review. Log out and back in if GNOME Shell changes take time to appear.

## Contributing

The goal is to share this service pack publicly with the Framework community. Reports from different Framework 16 configurations are especially useful.

- **Report a problem** — Open an issue with your hardware configuration, distribution, GNOME version, module name, steps to reproduce, and expected and actual behavior. Remove private details from logs, especially process arguments in power snapshots.
- **Propose a change** — Open a focused merge request for one module. Include setup and recovery instructions, the hardware you tested on, and how you verified the change. For installer changes, check both individual selection and `--all` preview.

## Changelog

### v1 — Initial release

- Introduced an interactive module checklist and command-line previews for four automated selections.
- Grouped six power-management components under `fw16-power-mgmt` and documented the system and desktop services separately.
- Added keyboard and numpad idle lighting, macOS-style input mappings, and a unified GNOME desktop preset.
- Documented manual setup for early boot Num Lock, power profiles, sleep policy, and resume workarounds.
