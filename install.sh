#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

modules=(hardware-firmware fw16-power-mgmt mac-input-map fw16-macos-desktop workstation-toolset)
declare -A titles=(
  [fw16-power-mgmt]='Power management'
  [hardware-firmware]='Hardware and Firmware'
  [workstation-toolset]='Linux workstation tools'
  [mac-input-map]='macOS-style input map'
  [fw16-macos-desktop]='macOS-style GNOME desktop'
)
lighting=(idle-lighting boot-lighting shutdown-lighting)
declare -A features=(
  [fw16-power-mgmt]='idle-dim diagnostics profiles boot-brightness sleep display-recovery hibernate-wifi vitals'
  [hardware-firmware]="driver-snapshot panel-replay touchpad-recovery numlock ${lighting[*]}"
  [workstation-toolset]='bash-customs apt-packages starship ghostty-style copyq-settings flameshot-settings openlogi insync bitwarden-desktop'
  [mac-input-map]='ghostty vscode xremap mouse touchpad'
  [fw16-macos-desktop]='arcmenu workspaces dock shortcuts thunar copyq flameshot preferences extensions'
)
declare -A labels=(
  [bash-customs]='Shell customs'
  [apt-packages]='APT packages'
  [starship]='Starship'
  [ghostty-style]='Ghostty'
  [copyq-settings]='CopyQ'
  [flameshot-settings]='Flameshot'
  [openlogi]='OpenLogi'
  [insync]='Insync'
  [bitwarden-desktop]='Bitwarden Desktop'
  [idle-dim]='Display idle dimming'
  [profiles]='AC and battery profiles'
  [boot-brightness]='Boot brightness'
  [sleep]='Lid and sleep policy'
  [display-recovery]='Display recovery'
  [hibernate-wifi]='Hibernate Wi-Fi recovery'
  [boot-lighting]='Keyboard boot backlight'
  [shutdown-lighting]='Shutdown backlight'
  [numlock]='LUKS Num Keypad'
  [driver-snapshot]='Driver diagnostics'
  [panel-replay]='Disable PSR/Replay (GRUB)'
  [touchpad-recovery]='Touchpad recovery at boot'
  [diagnostics]='Power diagnostics'
  [vitals]='Vitals sensor preferences'
  [idle-lighting]='Keyboard idle backlight'
  [ghostty]='Ghostty keybindings'
  [vscode]='VS Code keybindings'
  [xremap]='GNOME keybindings'
  [mouse]='Mouse preferences'
  [touchpad]='Touchpad preferences'
  [arcmenu]='ArcMenu and desktop search'
  [workspaces]='Activities and workspace shortcuts'
  [dock]='Dock, theme and cursor'
  [shortcuts]='Terminal, Settings and lock shortcuts'
  [thunar]='Thunar launcher'
  [copyq]='CopyQ launcher'
  [flameshot]='Flameshot launcher'
  [preferences]='Desktop, windows and Files'
  [extensions]='Replace GNOME extension lists'
)

opt_in=(panel-replay touchpad-recovery)
system_features=(profiles boot-brightness sleep display-recovery hibernate-wifi boot-lighting shutdown-lighting numlock "${opt_in[@]}")

fail() {
  printf '%s\n' "$*" >&2
  exit 1
}

require_commands() {
  local command_name
  for command_name in "$@"; do
    command -v "$command_name" >/dev/null || fail "Install $command_name before applying this selection."
  done
}

usage() {
  printf 'Framework 16 Linux Service Pack\n'
  printf 'Usage: %s [--all | MODULE | FEATURE ...] [--check | --apply]\n' "${0##*/}"
  printf 'Open the checklist with no arguments. Named selections preview by default.\n'
  printf 'The --all preset excludes panel-replay and touchpad-recovery. Select those explicitly.\n'
  for module in "${modules[@]}"; do
    printf '\n%s  (%s)\n' "${titles[$module]}" "$module"
    for feature in ${features[$module]}; do
      printf '  %-20s %s\n' "$feature" "${labels[$feature]}"
    done
  done
  printf '\nUse --check to verify prerequisites, or --uninstall FEATURE ... --apply to restore system features.\n'
}

declare -A selected=()
apply=false
check_only=false
action=install

full_desktop=false
select_module() {
  local feature
  if [[ $1 == fw16-macos-desktop ]]; then
    full_desktop=true
  fi
  for feature in ${features[$1]}; do
    selected[$feature]=1
  done
}

if (( $# == 0 )); then
  require_commands python3
  [[ -t 0 && -t 1 ]] || fail 'Use --all or pass module names when running outside a terminal.'

  catalog=(--opt-in "${opt_in[@]}")
  for module in "${modules[@]}"; do
    catalog+=(--module "${titles[$module]}" "${features[$module]}")
    for feature in ${features[$module]}; do
      catalog+=(--feature "$feature" "${labels[$feature]}")
    done
  done
  # Keep curses on the terminal and capture only confirmed feature names.
  choices=$(python3 installer/menu.py "${catalog[@]}" 3>&1 1>&2)
  [[ -n "$choices" ]] || exit 0
  mapfile -t picks <<< "$choices"
  set -- "${picks[@]}" --apply
fi

for argument in "$@"; do
  case "$argument" in
    "") fail "Empty selection." ;;
    --help|-h) usage; exit 0 ;;
    --apply) apply=true ;;
    --check) check_only=true ;;
    --uninstall) action=uninstall ;;
    --all|all)
      for module in "${modules[@]}"; do
        if [[ $module == hardware-firmware ]]; then
          for feature in driver-snapshot numlock "${lighting[@]}"; do selected[$feature]=1; done
        else
          select_module "$module"
        fi
      done
      ;;
    # Preserve the old presets without adding boot changes to existing scripts.
    kb-backlight) for feature in "${lighting[@]}"; do selected[$feature]=1; done ;;
    luks-numlock) selected[numlock]=1 ;;
    drivers-patches)
      selected[driver-snapshot]=1
      for feature in "${opt_in[@]}"; do selected[$feature]=1; done
      ;;
    readline) selected[readline]=1 ;;
    gnome-3-tweaks) selected[legacy-preferences]=1 ;;
    *)
      if [[ -v 'features[$argument]' ]]; then
        select_module "$argument"
      elif [[ -v 'labels[$argument]' ]]; then
        selected[$argument]=1
      else
        fail "Unknown module or feature: $argument"
      fi
      ;;
  esac
done

# The complete desktop already includes the former preferences preset.
if "$full_desktop"; then
  unset 'selected[legacy-preferences]'
fi

plan=()
# Keep the old CLI-only Readline selection for users of other terminals.
if [[ -v 'selected[ghostty]' ]]; then
  unset 'selected[readline]'
elif [[ -v 'selected[readline]' ]]; then
  plan+=('Bash Readline navigation')
fi
declare -A listed=()
for module in "${modules[@]}"; do
  items=()
  for feature in ${features[$module]}; do
    if [[ -v 'selected[$feature]' && ! -v 'listed[$feature]' ]]; then
      listed[$feature]=1
      items+=("$feature")
    fi
  done
  if (( ${#items[@]} )); then
    item_list=$(IFS=,; printf '%s' "${items[*]}")
    plan+=("${titles[$module]}" "  ${item_list//,/, }")
  fi
done
if [[ -v 'selected[legacy-preferences]' ]]; then
  plan+=('Legacy GNOME preferences and extension snapshot')
fi
(( ${#plan[@]} )) || fail 'Select at least one module or feature.'
if "$apply" && "$check_only"; then
  fail 'Choose either --apply or --check.'
fi
system_picks=()
for feature in "${system_features[@]}"; do
  if [[ -v 'selected[$feature]' ]]; then
    system_picks+=("$feature")
  fi
done
if [[ $action == uninstall ]]; then
  if "$check_only"; then fail 'Use --uninstall alone to preview restoration.'; fi
  (( ${#system_picks[@]} == ${#selected[@]} )) || fail 'Use --uninstall with individual system features only.'
  printf 'Restore the configuration saved before first installation\n'
fi
printf '%s\n' "${plan[@]}"
if (( ${#system_picks[@]} )); then
  if [[ -v 'selected[panel-replay]' ]]; then printf 'Will update GRUB for all AMD GPUs.\n'; fi
  if [[ -v 'selected[numlock]' ]]; then printf 'Will rebuild all initramfs images. Have a recovery boot option ready.\n'; fi
  printf 'Requires sudo: %s\n' "${system_picks[*]}"
fi
if [[ -v 'selected[apt-packages]' || -v 'selected[insync]' || -v 'selected[openlogi]' || -v 'selected[bitwarden-desktop]' ]]; then
  printf 'Missing packages require sudo. Installed applications are kept.\n'
fi
if ! "$apply" && ! "$check_only"; then exit 0; fi

[[ $EUID -ne 0 ]] || fail 'Run as your logged-in GNOME desktop user.'
[[ $(< /sys/class/dmi/id/sys_vendor) == Framework && $(< /sys/class/dmi/id/product_name) == 'Laptop 16'* ]] ||
  fail 'This installer expects a Framework Laptop 16.'

system_failed=false
if (( ${#system_picks[@]} )); then
  require_commands sudo
  if [[ $action == install ]]; then
    /usr/bin/python3 -I installer/system.py check "${system_picks[@]}" || system_failed=true
  fi
fi

# Package installation is independent of system file backup and restoration.
apt_picks=()
snap_bitwarden=false
tool_picks=()
tags=()
needs_backup=false
for feature in "${!selected[@]}"; do
  if [[ " ${system_picks[*]} " == *" $feature "* ]]; then
    continue
  fi
  if [[ " ${features[workstation-toolset]} " == *" $feature "* ]]; then
    case "$feature" in
      apt-packages)
        while read -r package || [[ -n $package ]]; do
          [[ -z $package || $package == \#* ]] && continue
          [[ $package =~ ^[a-z0-9][a-z0-9.+-]*[a-z0-9]$ ]] || fail "Invalid APT package: $package"
          if [[ $(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || :) != installed ]]; then
            apt_picks+=("$package")
          fi
        done < workstation-toolset/apt/packages.txt
        ;;
      openlogi|insync)
        if ! command -v "$feature" >/dev/null; then
          deb="${XDG_DATA_HOME:-$HOME/.local/share}/fw16-service-pack/packages/$feature.deb"
          [[ -f $deb && $deb == /* ]] || fail "Place the trusted vendor package at $deb first."
          [[ $(dpkg-deb -f "$deb" Package) == "$feature" ]] || fail "Unexpected package at $deb"
          apt_picks+=("$deb")
        fi
        ;;
      bitwarden-desktop)
        if ! command -v bitwarden >/dev/null && [[ ! -x /snap/bin/bitwarden ]]; then
          require_commands snap sudo
          snap_bitwarden=true
        fi
        ;;
      *) tool_picks+=("$feature") ;;
    esac
    continue
  fi
  case "$feature" in
    idle-dim) require_commands powerprofilesctl gdbus gsettings ;;
    driver-snapshot) require_commands lspci gdbus python3 journalctl ;;
    diagnostics) require_commands powerprofilesctl upower ;;
    idle-lighting)
      require_commands qmk_hid gdbus
      devices=$(qmk_hid -l)
      grep -ixq '32ac:0012' <<< "$devices" && grep -ixq '32ac:0014' <<< "$devices" || fail 'Verify that qmk_hid can access the Framework input modules.'
      ;;
    ghostty)
      if [[ ! -f "$HOME/.config/ghostty/config.ghostty" ]]; then
        [[ -v 'selected[ghostty-style]' && ${XDG_CONFIG_HOME:-$HOME/.config} == "$HOME/.config" ]] ||
          fail 'Create ~/.config/ghostty/config.ghostty before applying Ghostty keybindings.'
      fi
      tags+=(ghostty-bindings)
      ;;
    vscode)
      [[ -d "$HOME/.config/Code/User" ]] || fail 'Set up the VS Code user directory first.'
      tags+=(vscode-bindings)
      ;;
    xremap)
      [[ -x "$HOME/.local/bin/xremap" ]] || fail 'Install the GNOME xremap binary in ~/.local/bin first.'
      tags+=(xremap)
      ;;
    readline) tags+=(readline) ;;
    thunar|copyq|flameshot)
      tags+=("$feature")
      needs_backup=true
      ;;
    *) needs_backup=true ;;
  esac
done
if (( ${#apt_picks[@]} )); then
  require_commands sudo apt-get
  apt-get --simulate --no-remove install "${apt_picks[@]}"
fi
if (( ${#tool_picks[@]} )); then
  require_commands python3
  python3 -I installer/toolset.py check "${tool_picks[@]}"
fi
if (( ${#tags[@]} )); then
  require_commands ansible-playbook
fi
if [[ -v 'selected[idle-dim]' || -v 'selected[idle-lighting]' || -v 'selected[xremap]' ]]; then
  require_commands systemctl
  systemctl --user show-environment >/dev/null || fail 'The systemd user manager is unavailable.'
fi
if "$needs_backup"; then
  require_commands dconf
  if [[ -v 'selected[arcmenu]' || -v 'selected[extensions]' || -v 'selected[legacy-preferences]' ]]; then
    require_commands gnome-extensions
    extensions=$(gnome-extensions list) || fail 'Run from your logged-in GNOME desktop session.'
  fi
  if [[ -v 'selected[arcmenu]' ]]; then
    grep -Fxq 'arcmenu@arcmenu.com' <<< "$extensions" || fail 'Install the ArcMenu GNOME extension first.'
  fi
  if [[ -v 'selected[extensions]' || -v 'selected[legacy-preferences]' ]]; then
    require_commands python3 gsettings
    grep -Fxq 'mission-ws@geraldhofbauer.net' <<< "$extensions" || fail 'Install the Mission WS GNOME extension first.'
  fi
fi
if "$system_failed"; then
  fail 'Resolve the system checks or deselect those features. No changes were made.'
fi
if "$check_only"; then
  printf 'Prerequisite checks complete.\n'
  exit 0
fi
if (( ${#apt_picks[@]} )); then
  sudo apt-get --no-remove install "${apt_picks[@]}"
fi
if "$snap_bitwarden"; then
  sudo snap install bitwarden
fi
if "$needs_backup"; then
  backup_dir="${XDG_STATE_HOME:-$HOME/.local/state}/fw16-service-pack"
  mkdir -p "$backup_dir"
  backup=$(mktemp "$backup_dir/gnome-XXXXXXXX.ini")
  dconf dump /org/gnome/ > "$backup"
  printf 'Saved GNOME settings to %s\n' "$backup"
fi

if (( ${#system_picks[@]} )); then
  sudo /usr/bin/python3 -I installer/system.py "$action" "${system_picks[@]}"
fi

if (( ${#tool_picks[@]} )); then
  python3 -I installer/toolset.py install "${tool_picks[@]}"
fi

install_user_unit() {
  local directory=$1 unit=$2
  local target="$HOME/.config/systemd/user/$unit.service"
  local helper="$HOME/.local/bin/$unit"
  local action=start

  if ! cmp -s "$directory/$unit.service" "$target" || ! cmp -s "$directory/$unit" "$helper"; then
    action=restart
  fi
  install -D -C -m 0755 --backup=numbered "$directory/$unit" "$helper"
  install -D -C -m 0644 --backup=numbered "$directory/$unit.service" "$target"
  systemctl --user daemon-reload
  systemctl --user enable "$unit.service"
  systemctl --user "$action" "$unit.service"
  systemctl --user is-active --quiet "$unit.service"
  systemctl --user is-enabled --quiet "$unit.service"
  printf 'Verified %s\n' "$unit.service"
}

if [[ -v 'selected[driver-snapshot]' ]]; then
  install -D -C -m 0755 --backup=numbered hardware-firmware/fw16-driver-snapshot "$HOME/.local/bin/fw16-driver-snapshot"
fi
if [[ -v 'selected[diagnostics]' ]]; then
  install -D -C -m 0755 --backup=numbered fw16-power-mgmt/power-diagnostics/power-ai-snapshot "$HOME/.local/bin/power-ai-snapshot"
fi
if [[ -v 'selected[idle-dim]' ]]; then
  install_user_unit fw16-power-mgmt/display-idle-dim fw16-display-idle-dim
fi
if [[ -v 'selected[idle-lighting]' ]]; then
  install_user_unit hardware-firmware/kb-backlight fw16-backlight-idle
fi
if (( ${#tags[@]} )); then
  tag_list=$(IFS=,; printf '%s' "${tags[*]}")
  ansible-playbook ansible/workstation.yml --tags "$tag_list"
fi

# Filter the existing snapshots so a partial install only writes selected keys.
load_sections() {
  local root=$1 snapshot=$2 sections=$3
  awk -v sections="$sections" '
    /^\[/ { include = ($0 ~ ("^\\[(" sections ")\\]$")) }
    include { print }
  ' "$snapshot" | dconf load "$root"
}

for device in mouse touchpad; do
  if [[ -v 'selected[$device]' ]]; then
    load_sections /org/gnome/desktop/peripherals/ mac-input-map/mouse-touchpad/gnome-peripherals.ini "$device"
  fi
done

desktop=fw16-macos-desktop/gnome-desktop.ini
prefs=fw16-macos-desktop/preferences
if [[ -v 'selected[arcmenu]' ]]; then
  load_sections /org/gnome/ "$prefs/gnome-extensions.ini" shell/extensions/arcmenu
  sed -n '/^\[desktop\/wm\/keybindings\]$/p; /^activate-window-menu=/p' "$desktop" | dconf load /org/gnome/
  gnome-extensions enable arcmenu@arcmenu.com
fi
if [[ -v 'selected[workspaces]' ]]; then
  # The Alt+Space window menu binding belongs to ArcMenu.
  sed '/^activate-window-menu=/d' "$desktop" |
    load_sections /org/gnome/ - 'desktop/wm/keybindings|mutter/keybindings|shell/keybindings'
  load_sections /org/gnome/ "$prefs/gnome-extensions.ini" shell/extensions/tiling-assistant
fi
if [[ -v 'selected[dock]' ]]; then
  load_sections /org/gnome/ "$desktop" desktop/interface
  load_sections /org/gnome/ "$prefs/gnome-extensions.ini" shell/extensions/dash-to-dock
fi
if [[ -v 'selected[shortcuts]' ]]; then
  load_sections /org/gnome/ "$desktop" settings-daemon/plugins/media-keys
fi
if [[ -v 'selected[preferences]' ]]; then
  dconf load /org/gnome/ < "$prefs/gnome-3-tweaks.ini"
fi
if [[ -v 'selected[extensions]' ]]; then
  python3 "$prefs/extension-snapshot.py" | load_sections /org/gnome/ - 'shell|shell/extensions/(dash-in-panel|ding|hibernate-status-button)'
fi
if [[ -v 'selected[vitals]' ]]; then
  dconf load /org/gnome/ < fw16-power-mgmt/vitals/preferences.ini
fi
if [[ -v 'selected[legacy-preferences]' ]]; then
  bash "$prefs/apply.sh"
fi

printf 'Completed %s for %s feature(s).\n' "$action" "${#selected[@]}"
if [[ -v 'selected[panel-replay]' || -v 'selected[touchpad-recovery]' || -v 'selected[sleep]' || -v 'selected[numlock]' || -v 'selected[boot-lighting]' || -v 'selected[boot-brightness]' ]]; then
  printf 'Boot and lid policy changes take effect after a reboot.\n'
fi
