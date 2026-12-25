# Framework 16 Service Pack

Get more out of your Framework Laptop 16 on Linux. Choose how the display and keyboard respond to inactivity, tune your GNOME desktop, or bring familiar Mac shortcuts to Linux. You can install one feature group at a time and keep the rest of your setup.

**v1 · Reference system** — Framework Laptop 16 (AMD Ryzen 7040 Series), Ubuntu 26.04 LTS, GNOME on Wayland. The installer checks for a Framework Laptop 16 and a running GNOME session. Other hardware configurations still need community testing.

[Install](#installation) · [Explore the modules](#modules) · [Verify and recover](#verification-and-recovery) · [Contribute](#contributing) · [Changelog](#changelog)

## Installation

### 1. Get the service pack

Clone the repository using the URL from the **Code** menu, or extract the source archive. Open a terminal in the folder containing `install.sh`. Run the installer as your **regular desktop user** so it configures your GNOME session.

On Ubuntu, install the checklist and desktop tools if needed.

```bash
sudo apt install whiptail dconf-cli
bash install.sh --help
```

### 2. Choose your modules

The installer checks prerequisites when you apply your selection. Install the dependencies for the modules you want first. For a first run, try **Power management** to enable idle dimming and add a battery diagnostic command.

| Module | What the installer changes | What you need |
| --- | --- | --- |
| [Power management](#power-management) | Enables the idle dimming service and installs `power-ai-snapshot` | `powerprofilesctl`, `upower`, `gdbus`, `gsettings` |
| [Keyboard backlight](#keyboard-backlight) | Enables idle lighting for the keyboard and numpad | `qmk_hid -l` must work as your desktop user |
| [Mac input map](#mac-input-map) | Applies terminal shortcuts, xremap rules, and pointer preferences | Ansible, xremap, Ghostty, VS Code |
| [macOS-style GNOME desktop](#macos-style-gnome-desktop) | Applies desktop shortcuts, ArcMenu, theme, and dock preferences | Ansible and the ArcMenu extension |
| [GNOME 3 tweaks](#gnome-3-tweaks) | Loads desktop preferences and saved extension settings | Mission WS and the [extensions you use](gnome-3-tweaks/README.md#extensions) |
| [LUKS Num Lock](#luks-num-lock) | Manual setup for the early boot unlock screen | `initramfs-tools` and `setleds` |

### 3. Review and apply

```bash
bash install.sh
```

Press **Space** to select modules and **Enter** to review them. Choose **Yes** to apply. **Select all** includes the five automated selections above. Boot, hibernation, and hardware-specific recovery steps are manual.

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

## Modules

### Power management

| Component | Behavior | Setup |
| --- | --- | --- |
| [Idle dimming](fw16-power-mgmt/display-idle-dim/) | Dims after 30 seconds in balanced or power-saver mode when GNOME idle dimming is enabled. Restores brightness on activity. | Installer |
| [Power diagnostics](fw16-power-mgmt/power-diagnostics/) | Captures battery status, power profile, display brightness, and process activity on demand. | Installer |
| [Power profiles](fw16-power-mgmt/power-profiles/) | Selects performance on AC, balanced on battery, and power saver at 25% or below. A separate boot service sets initial brightness. | Manual |
| [Sleep policy](fw16-power-mgmt/sleep/) | Suspends on lid close and hibernates after two hours, including on AC. | Manual |
| [Display recovery](fw16-power-mgmt/display-recovery/) | Switches the internal panel to 60 Hz and back to 165 Hz VRR after hibernate. | Manual |
| [Wi-Fi recovery](fw16-power-mgmt/hibernate-wifi/) | Turns Wi-Fi off before hibernation and on again after resume. | Manual |

Check the [power guide](fw16-power-mgmt/README.md) before enabling the system services. The scripts assume a particular desktop account, panel layout, and backlight device. Verify that hibernation and resume work on your machine before changing the lid policy.

### Keyboard backlight

The [idle service](kb-backlight/fw16-backlight-idle) keeps the keyboard and numpad lit while you work, switches to a breathing effect after 10 idle seconds, and turns the lights off about 20 seconds later. Activity restores steady lighting. The [boot and shutdown helpers](docs/setup.md#keyboard-backlight) let you synchronize both modules outside the desktop session.

### Mac input map

- **Keyboard** — Use Left Alt in the Command position for copy, paste, and tab navigation. The installer configures Bash Readline, Ghostty, VS Code, and the xremap user service. See the [shortcut tables](mac-input-map/keyboard/README.md) for app-specific behavior.
- **Mouse and touchpad** — Restore pointer speeds, scrolling direction, and tap-to-click. The [gesture guide](mac-input-map/mouse-touchpad/README.md) also covers optional Logitech controls.
- **Hardware layout** — The [VIA backups](mac-input-map/keyboard/layout-backups/) are available for comparison. Keyboard firmware and physical key changes are manual.

Before installing, check that `ansible-playbook` is on your PATH, the GNOME-compatible xremap binary is executable at `~/.local/bin/xremap`, and both `~/.config/ghostty/config.ghostty` and `~/.config/Code/User/` exist.

### macOS-style GNOME desktop

Open search with **Alt+Space**, tap **Left Super** for ArcMenu, and switch workspaces with **Ctrl+Super+←/→**. The [desktop preset](fw16-macos-desktop/README.md) also configures the bottom dock, dark theme, and shortcuts for Thunar, CopyQ, and Flameshot. Install those applications separately to use their shortcuts.

### GNOME 3 tweaks

Customize the top bar, window controls, notifications, fonts, and Files preferences. Mission WS adds a drag handle to each workspace thumbnail in Activities so you can rearrange whole workspaces. Review the [preset and extension lists](gnome-3-tweaks/README.md) before applying them. The preset replaces your enabled and disabled extension lists and includes ArcMenu and dock settings that overlap with the desktop module.

### LUKS Num Lock

Enable the numeric keypad at the disk unlock prompt. This requires rebuilding the boot image. Review the [two initramfs hooks](luks-numlock/) and [manual setup notes](docs/setup.md#luks-num-lock) with a recovery method available.

## Verification and recovery

For lighting and dimming, check the service you installed. The installer enables each selected service at login. Look for both `enabled` and `active (running)`.

```bash
systemctl --user status fw16-display-idle-dim.service
systemctl --user status fw16-backlight-idle.service
```

To stop a service and disable it at login, use its unit name. For example, to turn off idle dimming run `systemctl --user disable --now fw16-display-idle-dim.service`.

For desktop changes, the installer prints the GNOME backup path. Mac input and desktop backups default to `~/.local/state/fw16-service-pack/`. GNOME 3 tweaks saves its own backup under `~/.config/`. If you applied both presets together, use the earliest backup from that run to recover the original values.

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

- Introduced an interactive module checklist and command-line previews for five automated selections.
- Grouped six power-management components under `fw16-power-mgmt` and documented the system and desktop services separately.
- Added keyboard and numpad idle lighting, Mac-style input mappings, and two GNOME presets.
- Documented manual setup for early boot Num Lock, power profiles, sleep policy, and resume workarounds.
