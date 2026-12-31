# Framework 16 Linux Service Pack

> **BETA — Testing is still in progress.** On Ubuntu 26.04, a repeat install in a virtual machine applied 26 features and skipped 12 that require physical hardware. Boot, sleep and device changes still need testing on a Framework 16.
>
> Start with `./install.sh --all --check`. Review the plan and back up your settings before applying changes. Keep a recovery boot option available for system changes.

Get more out of your Framework Laptop 16 on Linux. Choose how the display and keyboard respond to inactivity, tune your GNOME desktop, bring familiar macOS shortcuts to Linux, or configure your shell and desktop tools. You can install one feature group at a time and keep the rest of your setup.

**Reference system** — Framework Laptop 16 (AMD Ryzen 7040 Series), Ubuntu 26.04 LTS, GNOME Shell 50 or newer on Wayland. The installer checks the laptop model and the prerequisites for your selection. Other hardware configurations still need community testing.

[Modules](#modules) · [Installation](#installation) · [Verification and recovery](#verification-and-recovery) · [Contributing](#contributing) · [Changelog](#changelog)

## Modules

Pick a module or individual features. **Included** runs as your desktop user. **sudo** installs system files. **Opt-in** marks hardware workarounds excluded from the global selection. **Package** choices may need sudo and are outside the system restore feature. **Reference** links open layout backups or shortcut guides.

| Module | Feature | What it does | Setup |
| --- | --- | --- | --- |
| **[Hardware and Firmware](hardware-firmware/README.md)** | [Driver diagnostics](hardware-firmware/fw16-driver-snapshot) | Installs `fw16-driver-snapshot` to check the GPU, internal panel and touchpad on demand. | Included |
| | [Panel Replay and PSR](hardware-firmware/display-replay.md) | Adds the Radeon 780M flicker workaround to GRUB. It affects all AMD GPUs and may increase idle power use. | Opt-in · sudo |
| | [Touchpad recovery](hardware-firmware/touchpad-i2c-hid/README.md) | Enables a boot check that retries the PIXA3854 driver when the touchpad fails to initialize. | Opt-in · sudo |
| | [LUKS Num Keypad](docs/setup.md#luks-num-keypad) | Rebuilds the initramfs with `setleds` and enables Num Lock before disk unlock. | sudo |
| | [Fingerprint authentication](hardware-firmware/README.md#fingerprint-authentication) | Installs fprintd and enables PAM fingerprint authentication with password fallback for sudo, login and Bitwarden system unlock. | Opt-in · sudo |
| | [Keyboard idle backlight](hardware-firmware/kb-backlight/fw16-backlight-idle) | Keyboard and numpad start breathing after 10 idle seconds, go dark about 20 seconds later, and relight on activity. | Included |
| | [Keyboard boot backlight](hardware-firmware/kb-backlight/fw16-backlight-sync) | Sets both modules to the same brightness at startup. | sudo |
| | [Shutdown backlight](hardware-firmware/kb-backlight/fw16-before-bootloader) | Adds `fw16-reboot` and `fw16-poweroff` commands that restore steady, full lighting before shutdown. | sudo |
| **[Power management](fw16-power-mgmt/README.md)** | [Idle dimming](fw16-power-mgmt/display-idle-dim/) | Dims after 30 seconds in balanced or power-saver mode and brightens on activity. | Included |
| | [Power diagnostics](fw16-power-mgmt/power-diagnostics/) | Captures battery status, power profile, brightness, and process activity with `power-ai-snapshot`. | Included |
| | [Vitals](fw16-power-mgmt/README.md#vitals) | Shows battery watts, CPU speed and usage, memory use, and Wi-Fi quality in the top bar. | Included |
| | [AC and battery profiles](fw16-power-mgmt/power-profiles/) | Uses performance on AC, balanced on battery, and power saver at 25% or below. Sets brightness to 100%, 60%, or 40% respectively. | sudo |
| | [Boot brightness](fw16-power-mgmt/power-profiles/fw16-screen-brightness-100) | Sets the internal display to full brightness at startup. | sudo |
| | [Lid and sleep policy](fw16-power-mgmt/sleep/) | Suspends on lid close and hibernates after two hours, including on AC. | sudo |
| | [Display recovery](fw16-power-mgmt/display-recovery/) | Temporarily changes the internal panel refresh rate after hibernation, then restores the original mode. | sudo |
| | [Wi-Fi recovery](fw16-power-mgmt/hibernate-wifi/) | Turns Wi-Fi off before hibernation and back on after resume. | sudo |
| **[macOS-style input map](mac-input-map/README.md)** | [GNOME keybindings](mac-input-map/keyboard/config/xremap.yml.j2) | Uses Left Alt in the Command position for copy, paste, cut, undo, select all, and save. | Included |
| | [Ghostty keybindings](mac-input-map/keyboard/config/ghostty.keybinds) | Configures clipboard, tabs and panes, plus [Bash Readline](mac-input-map/keyboard/config/readline.inputrc) word navigation and prefix history search. | Included |
| | [VS Code](mac-input-map/keyboard/config/vscode.keybindings.jsonc) | Maps editor and terminal clipboard actions, terminal switching, splits, and command-line navigation. | Included |
| | Thunar | Switches tabs with **Left Alt+←/→**. | Included |
| | Firefox and Chrome | Keeps browser tab shortcuts and maps **Left Alt+U** to underline in editors such as Google Docs and Microsoft 365. | Included |
| | [Mouse and touchpad](mac-input-map/mouse-touchpad/README.md) | Sets pointer speed, acceleration, scroll direction, tap-to-click, and two-finger scrolling. | Included |
| | [Keyboard and numpad layouts](mac-input-map/keyboard/layout-backups/) | Provides VIA backups for comparing physical layouts and firmware layers. | Reference |
| | [Linux and macOS shortcuts](mac-input-map/keyboard/README.md) | Compares target shortcuts across apps, including Finder, iTerm2, and Office. | Reference |
| **[macOS-style GNOME desktop](fw16-macos-desktop/README.md)** | ArcMenu and search | Tap **Left Super** for the menu or **Alt+Space** for search. | Included |
| | Activities and workspaces | Switch with **Ctrl+Super+←/→** and drag whole workspace thumbnails with Mission WS. | Included |
| | [Global application menu](fw16-macos-desktop/README.md) | Adds Orbit Global Menu and its daemon to the top bar for the focused application, with shortcut-based fallback menus. | Included |
| | [Top bar on all monitors](fw16-macos-desktop/README.md) | Adds Multi Monitor Bar with functional top bars and mirrored indicators, including Orbit's menu, on secondary monitors. | Included |
| | App launchers | Adds shortcuts for Thunar, CopyQ, Flameshot, Terminal, and Settings. | Included |
| | [Thunar layout](fw16-macos-desktop/README.md) | Applies the saved Thunar toolbar buttons, view, hidden-files, sorting and image-preview preferences. | Included |
| | Dock and cursor | Places the dock at the bottom, keeps the dark color scheme, and sets a 24 px Yaru cursor. | Included |
| | [WhiteSur theme and icons](fw16-macos-desktop/theme/README.md) | Installs the pinned WhiteSur-Dark GTK/Shell theme and WhiteSur-dark icons, normalizes GTK3 window decorations, configures GTK4, and enables the User Themes extension. | Included |
| | [Desktop preferences](fw16-macos-desktop/preferences/README.md) | Configures window controls, tiling, notifications, fonts, the top bar, and Files. | Included |
| | [GNOME extensions](fw16-macos-desktop/preferences/README.md#extensions) | Restores desktop extension lists and preferences while preserving Vitals. Includes the bundled Flameshot pin window rule. | Included |
| **[Linux workstation tools](workstation-toolset/README.md)** | [Shell customs](workstation-toolset/shell/bash/) | Adds aliases, history settings, kubectl completion and the `k ns` helper. | Included |
| | [Starship](workstation-toolset/shell/starship/) | Enables a Tokyo Night prompt with Kubernetes context and namespace. | Included |
| | [Ghostty](workstation-toolset/ghostty/appearance.conf) | Applies the terminal font and contrast preferences separately from shortcuts. | Included |
| | [CopyQ](workstation-toolset/copyq/preferences.ini) | Configures clipboard window behavior, WhiteSur-Dark theme matching the GNOME palette, Pygments code highlighting in the preview pane, in-app shortcuts and Wayland paste with ydotool. | Included |
| | [Flameshot](workstation-toolset/flameshot/preferences.ini) | Builds Flameshot 15 from pinned source with the pin zoom rendering patch, monitor selection and pin window rule, then applies the capture toolbar, pin tool, annotations and PNG settings. | Included |
| | [Mousepad](workstation-toolset/mousepad/preferences.ini) | Installs Mousepad when missing, applies the WhiteSur-Dark editor color scheme and custom preferences, and sets it as the default plain-text editor. | Included |
| | [APT packages](workstation-toolset/apt/packages.txt) | Installs missing command-line utilities from an editable list. | Package |
| | [OpenLogi](workstation-toolset/openlogi/README.md) | Installs the vendor package when missing. Pair devices and configure gestures locally. | Package |
| | [Insync](workstation-toolset/insync/README.md) | Installs the vendor package when missing. Authorize accounts and choose sync folders locally. | Package |
| | [Bitwarden Desktop](workstation-toolset/README.md#package-choices) | Installs the verified official Bitwarden Desktop `.deb` when missing or keeps an installed package, then runs Bitwarden under XWayland through its desktop launcher and managed autostart so Orbit gets its full menu. | Package |

## Installation

### 1. Get the service pack

Clone the repository using the URL from the **Code** menu, or extract the source archive. Open a terminal in the folder containing `install.sh`. Run the installer as your **regular desktop user** so it configures your GNOME session.

On a fresh Ubuntu 26.04 Desktop installation, run `./install.sh`. You can start before installing Ansible or opening your applications for the first time. Use an internet connection for missing software. The installer asks for administrator access when needed.

### 2. Preview the setup (optional)

```bash
./install.sh --all --check
```

This checks local hardware, simulates APT changes and lists planned downloads without installing software, writing preferences or requesting device access. It uses the current APT indexes. The interactive installer can bootstrap Python 3 if it is missing. A read-only check needs Python 3 already available.

- **Ubuntu packages** are resolved from your selection. For example, Ghostty shortcuts pull in Ghostty and Ansible Core. CopyQ and Flameshot each install with either their shortcut or their preferences and add a desktop autostart entry so their tray icon appears after login. CopyQ preferences also install `ydotool` and enable its user service so selected items can paste on Wayland; this uses `/dev/uinput` input injection. Mousepad preferences install `mousepad` and `xdg-utils` when missing and set it as the default `text/plain` editor. Existing applications are kept. Close running tray apps before updating their settings.
- **First launch** folders are created for Ghostty and VS Code. Selecting VS Code installs the `code` Snap with classic confinement when no `code` executable exists, then writes keybindings. An existing editor installation is kept.
- **GNOME** needs an active, unlocked desktop and GNOME Shell 50 or newer. Update Ubuntu first on older development images; extension features fail the check until the Shell is upgraded. The installer asks you to confirm missing extensions in desktop dialogs. It waits for each extension to appear in GNOME Shell before applying its settings. If a dialog is still pending after 90 seconds, the installer keeps polling. Press Enter in the terminal if you dismissed the dialog. The extension preset replaces the enabled and disabled lists. [Review the lists](fw16-macos-desktop/preferences/README.md#extensions) before applying it.
- **Vendor software** uses [pinned downloads](installer/packages.py) for OpenLogi, Insync, Bitwarden Desktop, the RobotoMono Nerd Font family, xremap and the Framework keyboard helper. Flameshot 15 is built from pinned source with its pin zoom patch, so selecting Flameshot installs CMake, Qt 6 development packages and `patch` when missing. VS Code uses Snap. Remove any old Bitwarden Snap before or after installing the native package to avoid duplicate launchers. See the [tool guide](workstation-toolset/README.md) for trusted local DEBs. The theme feature downloads pinned WhiteSur GTK and icon sources and installs their build tools (`sassc`, `libglib2.0-dev-bin`, `libxml2-utils`, `gtk-update-icon-cache`) plus `gnome-shell-extension-user-theme` when missing.
- **Keyboard and input access** needs separate consent if your session lacks device permissions. CopyQ's `ydotool` paste may also ask separately for `/dev/uinput` write access. Read the [device access and recovery notes](docs/setup.md#device-access) before approving. Press Enter to decline and continue with other features.
- **Virtual machines and other PCs** can test the desktop, input preferences, diagnostic tools and workstation software. The installer skips Framework system changes, lighting and idle dimming, even if a VM advertises Framework SMBIOS values. On real hardware, unsupported components such as hibernation and display recovery are skipped individually. It never sets up swap or changes display modes to pass a check.

The summary separates applied features, skips and failures. Missing hardware is an expected skip. An extension that fails to install, including a dismissed dialog, counts as a failure. The command exits with an error on failure or if nothing can run. You can retry individual features. APT refuses removals. Have a recovery boot option available before applying [boot changes](docs/setup.md#system-changes-and-recovery) on the laptop.

### 3. Review and apply

```bash
bash install.sh
```

The animated header adapts to your terminal. For the full [Framework wordmark](https://commons.wikimedia.org/wiki/File:Framework_Computer_logo.svg) and subtitle, use a UTF-8 terminal with at least 133 columns and 29 rows. Use `FW16_NO_ANIMATION=1 ./install.sh` for static colors or `NO_COLOR=1 ./install.sh` for monochrome.

1. Use **↑/↓** to browse modules. The **Submodules** pane shows the features for the highlighted module. Hover over a row or navigate with the keyboard to read its description. Details appear on the right at 108 columns or more, or below the lists from 19 rows on narrower terminals. On terminals narrower than 80 columns, press **Tab** to switch panes.
2. Press **Space** to toggle every installable feature in a module, or **A** to toggle the global selection. **A** and `--all` include boot changes and skip the two driver workarounds. Selecting **Hardware and Firmware** directly includes both fixes. To pick just one feature, press **Tab** and toggle it with **Space**. You can also click a module name to browse it or click a checkbox to toggle it.
3. **Next (N)** moves from modules to submodules and then to review. **Prev (P)** takes you back with your choices intact. Scroll through the review with **↑/↓** or **Page Up/Page Down**.
4. Choose **Install (I)** on the review screen to apply your selections. **Exit (Esc)** cancels at any step.

**Administrator access** — Run the installer as your desktop user. System features and missing packages may prompt for `sudo` after prerequisite checks. Review the selection before installing. The installer never reboots the laptop.

**Power management** has eight checkboxes. AC and battery profiles and boot brightness can be selected independently. Select Vitals to install and enable the extension and restore its sensor preferences.

Ghostty and VS Code bindings can be installed independently. Ghostty keybindings include Bash line editing and history in `~/.inputrc`, which also affects other Readline applications. Choose **GNOME keybindings** (`xremap`) for Command-position clipboard shortcuts. Thunar tab navigation and browser shortcuts share the xremap rules. The Thunar launcher is a separate desktop choice.

Run `bash install.sh --help` for module and feature names. Combine either on the command line to preview your selection. Add `--check` to test prerequisites without writing files or `--apply` to install.

```bash
# Preview individual features from different modules
bash install.sh diagnostics ghostty touchpad

# Install just the Vitals sensor preferences
bash install.sh vitals --apply

# Preview a single module
bash install.sh fw16-power-mgmt

# Check one workaround before enabling it
bash install.sh touchpad-recovery --check
bash install.sh touchpad-recovery --apply

# Preview the global selection including the initramfs rebuild
bash install.sh --all
```

## Verification and recovery

### System features

Reapply a selection to upgrade it. The installer keeps the original files and service settings in `/var/lib/fw16-service-pack/`. Restore individual system features by name. If a workaround was already present before installation, restoring it puts that version back.

```bash
bash install.sh --uninstall touchpad-recovery
bash install.sh --uninstall touchpad-recovery --apply
```

A failed system installation triggers a rollback of that system batch. A later failure in a desktop task leaves the completed system batch installed. See [setup and recovery](docs/setup.md) for boot checks and backup limits.

### Desktop features

For lighting and dimming, check the service you installed. The installer enables each selected service at login. Look for both `enabled` and `active (running)`.

```bash
systemctl --user status fw16-display-idle-dim.service
systemctl --user status fw16-backlight-idle.service
systemctl --user status ydotool.service
```

To stop a service and disable it at login, use its unit name. For example, to turn off idle dimming run `systemctl --user disable --now fw16-display-idle-dim.service`.

The installer prints the backup path before changing GNOME settings. The default backup directory is `~/.local/state/fw16-service-pack/`.

```bash
# Substitute the backup path printed during installation
dconf load /org/gnome/ < /path/to/backup.ini
```

Loading a backup restores the keys it contains. Newly added keys and application configuration files need separate review. Log out and back in if GNOME Shell changes take time to appear.

## Contributing

Help test the beta on different Framework 16 configurations. Include which features the installer applied, skipped or failed.

- **Report a problem** — Open an issue with your hardware configuration, distribution, GNOME version, module name, steps to reproduce, and expected and actual behavior. Remove private details from logs, especially process arguments in power snapshots.
- **Propose a change** — Open a focused pull or merge request for one module. Include setup and recovery instructions, the hardware you tested on, and how you verified the change. For installer changes, check both individual selection and `--all` preview.

## Changelog

### v0.1.2-beta (2026-12-31)

- Replace WhiteSur's Finder-style Thunar and Files/Nautilus icons with a standard blue folder through the pinned theme icon overlay, and replace the 16 px missing-image fallback with a welcome image-preview icon for Thunar's empty sidebar preview placeholder.
- Persist the Thunar layout in `fw16-macos-desktop/thunar/preferences.xml`: the `thunar` feature applies toolbar buttons and menu visibility, details view, hidden files, date style, status-bar fields, sorting, sidebar and image-preview settings through `xfconf-query`.
- Make Thunar the default file manager (`inode/directory`), prefer the GTK portal for file chooser dialogs instead of Nautilus, and register Thunar for `org.freedesktop.FileManager1`.
- Add Thunar/Nautilus file-manager xremap shortcuts: Cmd+Shift+N creates an empty folder and Cmd+Click toggles individual selection. Enable xremap mouse support with `--mouse`.
- Map Enter to rename in Thunar main windows and add a context-scoped VS Code Explorer Enter binding for `renameFile`.
- Normalize GTK3 window decorations through the pinned theme overlay and a managed `~/.config/gtk-3.0/gtk.css` block: raise GTK3 fallback titlebars to the 42 px headerbar height, remove the horizontal separator lines and shadows between the titlebar, menubar, toolbar and content in Thunar and Mousepad, match Mousepad's toolbar background to its titlebar, align toolbar padding, and override Mousepad's request to shrink its headerbar.
- Add opt-in `fingerprint-auth` hardware feature: install `fprintd`, libfprint drivers and `libpam-fprintd`, enable the fprintd PAM profile with password fallback, and back up/restore PAM configuration on uninstall.
- Install Bitwarden Desktop from the verified official `.deb` (`2026.11.2`) instead of Snap, with a trusted local `.deb` override. The native package fixes the Snap tray-icon failure and avoids the `password-manager-service` interface requirement; document migrating from the Snap and system-authentication setup.
- Scope the Orbit menu workaround to Bitwarden: install a user-level desktop launcher override that sets `DISPLAY_MODE=X11` and `ELECTRON_OZONE_PLATFORM_HINT=x11`, plus a systemd user path watcher that keeps Bitwarden's regenerated autostart entry on the XWayland launcher. Other Electron, Qt and Firefox apps stay on native Wayland.
- Persist the tested WhiteSur-Dark GNOME theme baseline: install the pinned WhiteSur GTK/Shell theme and WhiteSur-dark icons from verified sources, manage GTK4 symlinks and dark preference, enable User Themes with the WhiteSur-Dark Shell theme, and restore previous files or Yaru on uninstall.
- Add macOS-style GNOME desktop options for Orbit Global Menu and Multi Monitor Bar: request/install the extensions, build and install Orbit's companion `global-menu` daemon from pinned source, enable them after the extension snapshot, and mirror the global menu on secondary displays. GTK 3 apps move their in-window menubar to the panel while the daemon runs.
- Restyle CopyQ with a fixed WhiteSur-Dark palette matching the current GNOME dark theme and blue accent, covering the list, toolbar, tabs, menus, search/edit fields, notifications, tooltips and a darker `#1c1c1c` item preview pane. Enable the item preview pane by default through a managed CopyQ start hook; `F7` still toggles it. Add a Pygments `monokai` Display command to syntax-highlight recognized code in the preview; tag an item with `code::python` (or another language) to force highlighting.
- Add Mousepad as the default plain-text editor: install it when missing, save and select a WhiteSur-Dark GtkSourceView color scheme, apply custom editor preferences, and set Mousepad for `text/plain`.
- Add CopyQ Wayland auto-paste using `ydotool`: install the package, enable the `ydotool` user service, and merge a managed `paste()` command into CopyQ's local commands without changing other commands or history. Quit CopyQ before applying, restart it afterwards, and approve the separate `/dev/uinput` request if prompted.
- Build Flameshot 15 from pinned source with the pin interaction and zoom rendering patch for per-monitor capture selection, coalesced anti-flicker zoom, sharp settled rendering, left-button-only pin dragging and double-click copy/save-close. Persist the `#cecece`/`#ffffff` Flameshot palette. Add the bundled `flameshot-pin@fw16-service-pack` extension so pinned screenshots stay on top and on all workspaces on GNOME Wayland and reassert those states after moving between monitors or workspaces. Log out and back in after installing the extension.
- Swap Left Alt and Left Super for Mac-layout Logitech keyboards so external Command and Option keys match the Framework layout.
- Require GNOME Shell 50 or newer for extension features and report older development-image shells during checks.
- Install the GTop typelib required by the Vitals extension when missing.
- Install VS Code through Snap when the VS Code feature is selected and `code` is missing.
- Install the complete RobotoMono Nerd Font family so terminal weights match the reference desktop.
- Autostart CopyQ and Flameshot at desktop login when either their launcher or settings feature is selected.
- Adopted GNU GPL version 3 or later for the service pack. The published beta snapshots are unchanged.
- Wait for GNOME to register extensions after a delayed response and report failed installations separately from expected hardware skips.
- Verify xremap after applying the desktop settings and roll back newly granted keyboard access if startup fails.
- Stage vendor packages where the APT sandbox can read them without changing your original files.
- Added dependency installation, GNOME extension prompts and first-run configuration for clean Ubuntu desktops.
- Isolated hardware checks so unsupported features no longer stop a mixed installation on a VM or laptop.

### v0.1.1-beta (2026-12-25)

- Grouped driver diagnostics, hardware workarounds, LUKS Num Keypad and keyboard backlight under Hardware and Firmware.
- Added descriptions to the picker and package choices for command-line utilities, OpenLogi, Insync and Bitwarden Desktop.
- Integrated Linux workstation tools with independent Bash, Starship, Ghostty, CopyQ and Flameshot presets.
- Added driver diagnostics and optional Panel Replay and touchpad workarounds.
- Added selectable system services, sleep hooks, boot lighting, and LUKS keypad support.
- Added prerequisite checks and per-feature restoration for system changes.
- Licensed the service pack under MIT and credited the author in the installer footer.
- Added a responsive installer banner and noninteractive key hints, and grouped Readline with Ghostty and GNOME keybindings.

### v0.1.0-beta

- Introduced interactive module and feature checklists with command-line previews.
- Grouped six power-management components under `fw16-power-mgmt` and documented the system and desktop services separately.
- Added keyboard and numpad idle lighting, macOS-style input mappings, and a unified GNOME desktop preset.
- Documented manual setup for early boot Num Lock, power profiles, sleep policy, and resume workarounds.

## Author and license

Copyright © 2026 Jordi Bericat ([jbericat](https://github.com/jbericat)).

You can redistribute and modify Framework 16 Linux Service Pack under the [GNU General Public License](LICENSE), version 3 or, at your option, any later version (`GPL-3.0-or-later`). The software comes without warranty.

This license applies to the project's original work. The upstream [Starship presets](workstation-toolset/shell/starship/) retain their [ISC notice](workstation-toolset/shell/starship/LICENSE-ISC). Applications, extensions and fonts installed separately retain their own licenses.

This is an independent community project. Framework Computer Inc. does not sponsor or endorse it. All trademarks belong to their respective owners.
