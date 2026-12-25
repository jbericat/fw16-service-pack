# Linux workstation tools

Configure a Framework 16 for Bash, Kubernetes work, desktop screenshots and clipboard history. The profiles live in this repository. A second checkout is unnecessary.

## Quick start

Install the tools you use. On Ubuntu 26.04, these packages are available from the distribution repositories.

```bash
sudo apt install bash bash-completion starship ghostty copyq flameshot
```

Install RobotoMono Nerd Font Mono for the prompt icons and Ghostty. Quit CopyQ and Flameshot from the tray before changing their preferences. Run these commands from the service pack root as your desktop user.

```bash
# Preview all five settings
bash install.sh workstation-toolset

# Check and apply just the shell and terminal features
bash install.sh bash-customs starship ghostty-style --check
bash install.sh bash-customs starship ghostty-style --apply

# Apply both app profiles
bash install.sh copyq-settings flameshot-settings --apply
```

| Feature | What changes | How to check |
| --- | --- | --- |
| [Bash](shell/bash/bashrc) · `bash-customs` | Adds history settings, color aliases, local executable paths and optional fzf integration. When kubectl is present, adds completion and a [k wrapper](shell/bash/functions.bash). | In a new Bash session, run `alias ll` and `type k`. Use `k ns NAME` only when you intend to change the current context's namespace. |
| [Starship](shell/starship/starship.toml) · `starship` | Enables the Tokyo Night prompt, Bash indicator, current Kubernetes context and namespace. Two [alternative themes](shell/starship/themes/) are included. | Open a new terminal and run `starship explain`. |
| [Ghostty](ghostty/appearance.conf) · `ghostty-style` | Sets RobotoMono Nerd Font Mono and minimum contrast of 4.5 in `ghostty/config.ghostty`. | Reopen Ghostty. Use [input mapping](../mac-input-map/keyboard/README.md) for tab, pane and clipboard bindings. |
| [CopyQ](copyq/preferences.ini) · `copyq-settings` | Merges window, tray, theme and in-app shortcuts. Leaves clipboard data, retention, tabs, commands and plugins local. | Reopen CopyQ and try a dummy clipboard item. |
| [Flameshot](flameshot/preferences.ini) · `flameshot-settings` | Merges the toolbar, annotation colors, pin tool, copy behavior and PNG format. Preserves your screenshot directory. | Set a local save folder, then capture, pin and copy a test region. Verify the saved PNG. |

The [GNOME desktop module](../fw16-macos-desktop/README.md) owns the global shortcuts. Select `copyq` for **Super+Alt+V** and `flameshot` for **Ctrl+Super+X**. Use `ghostty` in the input map for terminal shortcuts. These choices work independently of the appearance profiles.

## Local setup

| Tool | Setup |
| --- | --- |
| [OpenLogi](openlogi/README.md) | Pair the mouse locally and follow the gesture and DPI reference. Device and receiver IDs stay on your laptop. |
| [Insync](insync/README.md) | Install the Linux desktop client, authorize each account and choose sync folders locally. |
| Bitwarden CLI | Install the CLI separately. Check `bw status` before using it. Keep session keys and vault credentials out of startup files and Git. |
| Notes and tasks | Tool selection is still open. |

## Backups and removal

The installer checks the selected commands and writes preferences as your desktop user. It never installs packages, stops apps or signs in. It prints a backup directory under `~/.local/state/fw16-service-pack/` when replacing files. Config and state locations follow `XDG_CONFIG_HOME` and `XDG_STATE_HOME` when set.

Bash and Starship add separate marked blocks to `~/.bashrc`. The scripts and themes live in `~/.config/fw16-service-pack/shell/`. The Starship block sets `STARSHIP_CONFIG` for Bash, leaving the original `~/.config/starship.toml` on disk. Keep custom context names in a local theme and set `STARSHIP_CONFIG` after the managed block to use it.

To remove a shell feature, delete its marked block and open a new Bash session. Ghostty uses the same block convention. For CopyQ or Flameshot, quit the app and restore its previous file or revert the individual keys. On a first install with no prior file, remove only the settings you added. Keep backups private.
