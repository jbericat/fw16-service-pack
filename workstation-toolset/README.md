# Linux workstation tools

Configure a Framework 16 for Bash, Kubernetes work, desktop screenshots and clipboard history. The profiles live in this repository. A second checkout is unnecessary.

## Quick start

Run the installer as your desktop user. It installs missing Ubuntu dependencies for the selected profiles. Starship and the Ghostty appearance profile install the full RobotoMono Nerd Font family for your user when missing. The CopyQ profile also installs `ydotool` and enables its user service for Wayland paste. Quit CopyQ and Flameshot completely, including their tray processes, before changing their preferences. Run these commands from the service pack root as your desktop user.

```bash
# Preview the entire module
bash install.sh workstation-toolset

# Check and apply just the shell and terminal features
bash install.sh bash-customs starship ghostty-style --check
bash install.sh bash-customs starship ghostty-style --apply

# Apply both app profiles
bash install.sh copyq-settings flameshot-settings --apply
```

| Feature | What changes | How to check |
| --- | --- | --- |
| [Shell customs](shell/bash/bashrc) · `bash-customs` | Adds history settings, color aliases, local executable paths and optional fzf integration. When kubectl is present, adds completion and a [k wrapper](shell/bash/functions.bash). | In a new Bash session, run `alias ll` and `type k`. Use `k ns NAME` only when you intend to change the current context's namespace. |
| [Starship](shell/starship/starship.toml) · `starship` | Enables the Tokyo Night prompt, Bash indicator, current Kubernetes context and namespace. Two [alternative themes](shell/starship/themes/) are included. | Open a new terminal and run `starship explain`. |
| [Ghostty](ghostty/appearance.conf) · `ghostty-style` | Sets RobotoMono Nerd Font Mono and minimum contrast of 4.5 in `ghostty/config.ghostty`. | Reopen Ghostty. Use [input mapping](../mac-input-map/keyboard/README.md) for tab, pane and clipboard bindings. |
| [CopyQ](copyq/preferences.ini) · `copyq-settings` | Adds `~/.config/autostart/copyq.desktop`, merges window, tray, theme and in-app shortcuts, installs `ydotool` and `python3-pygments`, enables the `ydotool` user service, installs the `fw16-items.css` theme template and merges the managed paste, preview-default and code-highlighting commands into `~/.config/copyq/copyq-commands.ini`. Leaves clipboard data, retention, tabs, other commands and plugins local. | Quit CopyQ, apply, start CopyQ again, then select a dummy clipboard item in a text field to confirm automatic paste and check the preview pane. If `/dev/uinput` access is missing, approve the separate prompt described in [device access](../docs/setup.md#device-access). |
| [Flameshot](flameshot/preferences.ini) · `flameshot-settings` | Adds `~/.config/autostart/flameshot.desktop`, builds Flameshot 15.0.0 from pinned source with the pin zoom rendering patch, installs the bundled pin window extension, then merges the toolbar, annotation colors, pin tool, copy behavior and PNG format. Preserves your screenshot directory. Log out and back in once to load the extension. | Sign out and back in, check the tray icon, set a local save folder, then capture, pin and copy a test region. On multiple displays, check the monitor selector. Zoom a pin on both displays to confirm smooth updates and a sharp settled image. Move the pin between displays/workspaces and confirm it stays above other windows and visible on every workspace. Right-click **Copy to clipboard** should copy without starting a window move, and double-clicking a pin should copy/save (when **Copy on double click** is enabled) and close it. Verify the saved PNG. |
| [Mousepad](mousepad/preferences.ini) · `mousepad-settings` | Installs Mousepad when missing, saves the [WhiteSur-Dark GtkSourceView scheme](mousepad/fw16-whitesur-dark.xml) to `~/.local/share/gtksourceview-4/styles/fw16-whitesur-dark.xml`, selects it, applies the included editor preferences and sets Mousepad as the default `text/plain` editor. | Restart Mousepad, confirm the WhiteSur Dark color scheme in Preferences, and open a `.txt` file to confirm Mousepad opens. |

The Mousepad profile keeps the custom editor preferences (font, wrapping, line numbers, tabs and backups) and matching WhiteSur-Dark theme colors. The scheme is saved in the user GtkSourceView style directory so Mousepad selects it internally.

The Ghostty appearance profile sets `RobotoMono Nerd Font Mono`. Ubuntu's default terminal (Ptyxis) keeps the system monospace font unless you change it in its preferences or GNOME Settings.

CopyQ uses a fixed WhiteSur-Dark palette derived from the reference GNOME theme: `#242424` list background, `#2c2c2c` alternate rows and tabs, `#333333`/`#373737` menus and toolbars, `#dedede` text, `#0860F2` blue selection, `#2a2a2a` tooltips and a slightly darker `#1c1c1c` item preview pane. It does not follow later GNOME theme or accent changes automatically. A managed `onItemsLoaded` script command enables the preview pane when CopyQ loads tabs; `F7` toggles it. A managed Display command highlights recognized code in the preview with Pygments using the dark `monokai` style; add a `code::python`-style tag to force a language. To reapply or change the theme, edit `workstation-toolset/copyq/preferences.ini` or `copyq/items.css`, close CopyQ and rerun `copyq-settings`; the installer backs up the previous `copyq.conf`, `copyq-commands.ini` and `themes/fw16-items.css`, which can be restored to revert.

The [GNOME desktop module](../fw16-macos-desktop/README.md) owns the global shortcuts. Select `copyq` for **Super+Alt+V** and `flameshot` for **Ctrl+Super+X**. Use `ghostty` in the input map for terminal shortcuts. These choices work independently of the appearance profiles.

## Package choices

These four checkboxes are independent. Selecting the whole module or the global preset includes all four. Run `bash install.sh apt-packages --check` to simulate installation of missing utilities. Use `--apply` to install. Package operations can require sudo and remain installed if another component fails.

| Tool | Installer action |
| --- | --- |
| [APT packages](apt/packages.txt) · `apt-packages` | Install missing utilities including htop, fzf, jq, Git, rsync and power tools. Edit the file to change the selection. |
| [OpenLogi](openlogi/README.md) · `openlogi` | Keep the installed app or install a verified download or trusted local DEB. Pair devices and configure gestures locally. |
| [Insync](insync/README.md) · `insync` | Keep the installed app or install a verified download or trusted local DEB. Sign in and choose sync folders locally. |
| Bitwarden Desktop · `bitwarden-desktop` | Install the verified official Bitwarden Desktop `.deb` (`2026.11.2`) if missing, or use a trusted local `bitwarden.deb`. Keep an installed `bitwarden` package. Install a Bitwarden-only XWayland desktop launcher override and a `fw16-bitwarden-autostart.path` user watcher that keeps Bitwarden's regenerated autostart entry on that launcher, so Orbit Global Menu receives its full menu while other apps stay on native Wayland. Sign in locally. The CLI is separate. |

On Ubuntu 26.04 amd64 the installer downloads pinned Flameshot 15.0.0 source plus its pinned Qt-Color-Widgets and KDSingleApplication sources, applies [`pin-zoom-flicker.patch`](flameshot/pin-zoom-flicker.patch) and builds a local package. Selecting Flameshot installs the required CMake, Qt 6 development and `patch` packages when missing. The patch coalesces wheel/pinch zoom updates outside painting and adds a settled smooth render from the original screenshot; it is adapted from upstream PR #4977. The build keeps the monitor selector for multi-display capture and includes the pin window behavior. OpenLogi, Insync and Bitwarden Desktop use pinned downloads. To override any of them, obtain trusted packages from [Flameshot](https://github.com/flameshot-org/flameshot/releases), [OpenLogi](https://github.com/AprilNEA/OpenLogi/releases), [Insync](https://www.insynchq.com/downloads) and [Bitwarden](https://github.com/bitwarden/clients/releases). Save them as `flameshot.deb`, `openlogi.deb`, `insync.deb` and `bitwarden.deb` under `${XDG_DATA_HOME:-$HOME/.local/share}/fw16-service-pack/packages/`. The installer checks package names and simulates APT changes before applying them. Local overrides take precedence and are trusted by you; the pinned checksums apply only to downloads. The Bitwarden `.deb` avoids the Snap tray-icon failure and its `password-manager-service` requirement; remove the old Snap separately so only one launcher remains.

The [reference inventory](apt/manual-inventory.txt) records 425 names from `apt-mark showmanual` on the reference laptop. This includes Ubuntu base packages, Thunar and Parole. The Xfce desktop and Xubuntu presets have been removed. Only the curated 23-package list is used for installation.

## Local setup

| Tool | Setup |
| --- | --- |
| [OpenLogi](openlogi/README.md) | Pair the mouse locally and follow the gesture and DPI reference. Device and receiver IDs stay on your laptop. |
| [Insync](insync/README.md) | Install the Linux desktop client, authorize each account and choose sync folders locally. |
| Bitwarden Desktop | If migrating from the Bitwarden Snap, quit Bitwarden and remove the Snap with `sudo snap remove bitwarden` before signing in again to avoid duplicate launchers. Install the native `.deb` with `bitwarden-desktop --apply`. Restart Bitwarden after applying; `pgrep -a -f bitwarden-app` should show `--ozone-platform=x11`, and `systemctl --user status fw16-bitwarden-autostart.path` should be active. Sign in locally, unlock once with the master password, then enable **File → Settings → Security → Unlock with system authentication** after installing the opt-in `fingerprint-auth` feature; native Bitwarden creates its polkit policy through a `pkexec` prompt. Keep the login keyring unlocked, including after fingerprint-only GDM logins. Remove the native app with `sudo apt remove bitwarden` if needed; keep account data out of logs and Git. |
| Bitwarden CLI | Install the CLI separately. Check `bw status` before using it. Keep session keys and vault credentials out of startup files and Git. |
| Notes and tasks | Tool selection is still open. |

## Backups and removal

The installer writes preferences as your desktop user. It leaves running apps and account sign-in under your control. It prints a backup directory under `~/.local/state/fw16-service-pack/` when replacing files. Config and state locations follow `XDG_CONFIG_HOME` and `XDG_STATE_HOME` when set.

Bash and Starship add separate marked blocks to `~/.bashrc`. The scripts and themes live in `~/.config/fw16-service-pack/shell/`. The Starship block sets `STARSHIP_CONFIG` for Bash, leaving the original `~/.config/starship.toml` on disk. Keep custom context names in a local theme and set `STARSHIP_CONFIG` after the managed block to use it.

To remove a shell feature, delete its marked block and open a new Bash session. Ghostty uses the same block convention. For CopyQ or Flameshot, quit the app and restore its previous file or revert the individual keys. A local `flameshot.deb` override can hold the previous upstream package if needed; otherwise removing the built package with `sudo apt remove flameshot` reverts it along with the build dependencies left installed. For CopyQ, also disable and stop the paste helper with `systemctl --user disable --now ydotool.service`, then remove the managed `fw16_wayland_paste` command or restore `copyq-commands.ini` from the backup printed during installation. For Bitwarden, disable and stop `fw16-bitwarden-autostart.path`, remove the local desktop override, helper and both user unit files, then restart Bitwarden; restore or delete its autostart entry if needed. For Mousepad, restore or adjust the color scheme and preferences in Mousepad Preferences (or with `gsettings`), remove or restore `fw16-whitesur-dark.xml` from the installer backup, and reset the default editor with `xdg-mime default org.gnome.TextEditor.desktop text/plain` if needed. On a first install with no prior file, remove only the settings you added. Keep backups private.
