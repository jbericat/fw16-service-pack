# Linux workstation tools

Configure a Framework 16 for Bash, Kubernetes work, desktop screenshots and clipboard history. The profiles live in this repository. A second checkout is unnecessary.

## Quick start

Run the installer as your desktop user. It installs missing Ubuntu dependencies for the selected profiles. Starship and the Ghostty appearance profile install RobotoMono Nerd Font Mono for your user when missing. Quit CopyQ and Flameshot from the tray before changing their preferences. Run these commands from the service pack root as your desktop user.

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
| [CopyQ](copyq/preferences.ini) · `copyq-settings` | Merges window, tray, theme and in-app shortcuts. Leaves clipboard data, retention, tabs, commands and plugins local. | Reopen CopyQ and try a dummy clipboard item. |
| [Flameshot](flameshot/preferences.ini) · `flameshot-settings` | Merges the toolbar, annotation colors, pin tool, copy behavior and PNG format. Preserves your screenshot directory. | Set a local save folder, then capture, pin and copy a test region. Verify the saved PNG. |

The [GNOME desktop module](../fw16-macos-desktop/README.md) owns the global shortcuts. Select `copyq` for **Super+Alt+V** and `flameshot` for **Ctrl+Super+X**. Use `ghostty` in the input map for terminal shortcuts. These choices work independently of the appearance profiles.

## Package choices

These four checkboxes are independent. Selecting the whole module or the global preset includes all four. Run `bash install.sh apt-packages --check` to simulate installation of missing utilities. Use `--apply` to install. Package operations can require sudo and remain installed if another component fails.

| Tool | Installer action |
| --- | --- |
| [APT packages](apt/packages.txt) · `apt-packages` | Install missing utilities including htop, fzf, jq, Git, rsync and power tools. Edit the file to change the selection. |
| [OpenLogi](openlogi/README.md) · `openlogi` | Keep the installed app or install a verified download or trusted local DEB. Pair devices and configure gestures locally. |
| [Insync](insync/README.md) · `insync` | Keep the installed app or install a verified download or trusted local DEB. Sign in and choose sync folders locally. |
| Bitwarden Desktop · `bitwarden-desktop` | Install the `bitwarden` Snap if the desktop command is missing. Sign in locally. The CLI is separate. |

On Ubuntu 26.04 amd64 the installer downloads pinned builds of OpenLogi and Insync and checks their SHA-256 digests. To override a download, obtain trusted Debian packages from [OpenLogi](https://github.com/AprilNEA/OpenLogi/releases) and [Insync](https://www.insynchq.com/downloads). Save them as `openlogi.deb` and `insync.deb` under `${XDG_DATA_HOME:-$HOME/.local/share}/fw16-service-pack/packages/`. The installer checks package names and simulates APT changes before applying them. Local overrides take precedence and are trusted by you. The pinned checksums apply only to downloads.

The [reference inventory](apt/manual-inventory.txt) records 425 names from `apt-mark showmanual` on the reference laptop. This includes Ubuntu base packages, Thunar and Parole. The Xfce desktop and Xubuntu presets have been removed. Only the curated 23-package list is used for installation.

## Local setup

| Tool | Setup |
| --- | --- |
| [OpenLogi](openlogi/README.md) | Pair the mouse locally and follow the gesture and DPI reference. Device and receiver IDs stay on your laptop. |
| [Insync](insync/README.md) | Install the Linux desktop client, authorize each account and choose sync folders locally. |
| Bitwarden CLI | Install the CLI separately. Check `bw status` before using it. Keep session keys and vault credentials out of startup files and Git. |
| Notes and tasks | Tool selection is still open. |

## Backups and removal

The installer writes preferences as your desktop user. It leaves running apps and account sign-in under your control. It prints a backup directory under `~/.local/state/fw16-service-pack/` when replacing files. Config and state locations follow `XDG_CONFIG_HOME` and `XDG_STATE_HOME` when set.

Bash and Starship add separate marked blocks to `~/.bashrc`. The scripts and themes live in `~/.config/fw16-service-pack/shell/`. The Starship block sets `STARSHIP_CONFIG` for Bash, leaving the original `~/.config/starship.toml` on disk. Keep custom context names in a local theme and set `STARSHIP_CONFIG` after the managed block to use it.

To remove a shell feature, delete its marked block and open a new Bash session. Ghostty uses the same block convention. For CopyQ or Flameshot, quit the app and restore its previous file or revert the individual keys. On a first install with no prior file, remove only the settings you added. Keep backups private.
