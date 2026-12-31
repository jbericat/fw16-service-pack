#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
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
  [hardware-firmware]="driver-snapshot panel-replay touchpad-recovery numlock fingerprint-auth ${lighting[*]}"
  [workstation-toolset]='bash-customs apt-packages starship ghostty-style copyq-settings flameshot-settings mousepad-settings openlogi insync bitwarden-desktop'
  [mac-input-map]='ghostty vscode xremap mouse touchpad'
  [fw16-macos-desktop]='arcmenu workspaces dock theme shortcuts thunar copyq flameshot global-menu multimonitor-bar preferences extensions'
)
declare -A labels=(
  [bash-customs]='Shell customs'
  [apt-packages]='APT packages'
  [starship]='Starship'
  [ghostty-style]='Ghostty'
  [copyq-settings]='CopyQ'
  [flameshot-settings]='Flameshot'
  [mousepad-settings]='Mousepad'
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
  [fingerprint-auth]='Fingerprint authentication'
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
  [dock]='Dock and cursor'
  [theme]='WhiteSur theme and icons'
  [shortcuts]='Terminal, Settings and lock shortcuts'
  [thunar]='Thunar launcher'
  [copyq]='CopyQ launcher'
  [flameshot]='Flameshot launcher'
  [global-menu]='Global application menu'
  [multimonitor-bar]='Top bar on all monitors'
  [preferences]='Desktop, windows and Files'
  [extensions]='Replace GNOME extension lists'
)

opt_in=(panel-replay touchpad-recovery fingerprint-auth)
system_features=(profiles boot-brightness sleep display-recovery hibernate-wifi boot-lighting shutdown-lighting numlock "${opt_in[@]}")

fail() {
  printf '%s\n' "$*" >&2
  exit 1
}

ensure_python() {
  if [[ ! -x /usr/bin/python3 ]]; then
    [[ $1 == --apply ]] || fail 'Python 3 is missing. Run ./install.sh to bootstrap the installer.'
    printf 'The installer requires Python 3. Installing it from Ubuntu.\n'
    sudo apt-get update
    sudo apt-get --no-remove install python3
  fi
}

usage() {
  printf 'Framework 16 Linux Service Pack\n'
  printf 'Copyright (C) 2026 Jordi Bericat | GPL-3.0-or-later | No warranty. See LICENSE.\n'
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
  [[ -t 0 && -t 1 ]] || fail 'Use --all or pass module names when running outside a terminal.'

  ensure_python --apply
  catalog=(--opt-in "${opt_in[@]}")
  for module in "${modules[@]}"; do
    catalog+=(--module "${titles[$module]}" "${features[$module]}")
    for feature in ${features[$module]}; do
      catalog+=(--feature "$feature" "${labels[$feature]}")
    done
  done
  # Keep curses on the terminal and capture only confirmed feature names.
  choices=$(/usr/bin/python3 installer/menu.py "${catalog[@]}" 3>&1 1>&2)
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
      for feature in panel-replay touchpad-recovery; do selected[$feature]=1; done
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
  if [[ -v 'selected[theme]' ]]; then
    (( ${#selected[@]} == 1 )) || fail 'Use --uninstall theme alone or individual system features.'
  else
    (( ${#system_picks[@]} == ${#selected[@]} )) || fail 'Use --uninstall with individual system features only.'
  fi
  printf 'Restore the configuration saved before first installation\n'
fi
printf '%s\n' "${plan[@]}"
if ! "$apply" && ! "$check_only"; then
  if (( ${#system_picks[@]} )); then
    if [[ -v 'selected[panel-replay]' ]]; then printf 'Will update GRUB for all AMD GPUs if supported.\n'; fi
    if [[ -v 'selected[numlock]' ]]; then printf 'Will rebuild initramfs if supported. Have a recovery boot option ready.\n'; fi
    printf 'Requires sudo: %s\n' "${system_picks[*]}"
  fi
  if [[ $action == install ]]; then
    printf 'Missing dependencies may require sudo. Use --check to see the plan.\n'
  fi
  exit 0
fi

[[ $EUID -ne 0 ]] || fail 'Run as your logged-in GNOME desktop user.'
if [[ $action == uninstall ]]; then
  ensure_python --apply
  if [[ -v 'selected[theme]' ]]; then
    /usr/bin/python3 -B -m installer.theme uninstall
    printf 'Restoration complete.\n'
    exit 0
  fi
  sudo /usr/bin/python3 -I installer/system.py uninstall "${system_picks[@]}"
  printf 'Restoration complete. Reboot to pick up boot and sleep changes.\n'
  exit 0
fi

mode=--check
if "$apply"; then mode=--apply; fi
ensure_python "$mode"
# Only the machine-readable result goes through FD 3. Package prompts stay visible.
skipped=()
failed=()
requested=${#selected[@]}
finished=false
summary() {
  local status=$? item heading=Installation
  if "$check_only"; then heading=Check; fi
  printf '\nFramework 16 · %s summary\n' "$heading"
  if "$finished"; then
    if "$check_only"; then
      printf 'Eligible: %d of %d. No changes made.\n' "${#selected[@]}" "$requested"
    else
      printf 'Applied: %d of %d\n' "${#selected[@]}" "$requested"
    fi
  else
    printf 'Stopped before completion (exit %d). Some changes may already have been made.\n' "$status"
  fi
  printf 'Skipped: %d  Failed: %d\n' "${#skipped[@]}" "${#failed[@]}"
  for item in "${skipped[@]}"; do printf 'Skipped %s\n' "$item"; done
  for item in "${failed[@]}"; do printf 'Failed %s\n' "$item" >&2; done
}
trap summary EXIT
if ! result=$(/usr/bin/python3 -B -m installer.prepare "$mode" "${!selected[@]}" 3>&1 1>&2); then
  failed+=("dependency setup: see error above")
  exit 1
fi
while read -r status feature reason; do
  case "$status" in
    ready) continue ;;
    skipped) skipped+=("$feature: $reason") ;;
    failed) failed+=("$feature: $reason") ;;
    *) fail 'Invalid dependency result.' ;;
  esac
  unset 'selected[$feature]'
done <<< "$result"

if "$check_only" || (( ${#selected[@]} == 0 )); then
  finished=true
  (( ${#failed[@]} == 0 && ${#selected[@]} > 0 )) || exit 1
  exit 0
fi
trap 'failed+=("installation stopped at install.sh line $LINENO")' ERR

system_picks=()
for feature in "${system_features[@]}"; do
  if [[ -v 'selected[$feature]' ]]; then system_picks+=("$feature"); fi
done
if (( ${#system_picks[@]} )); then
  if [[ -v 'selected[panel-replay]' ]]; then printf 'Updating GRUB for all AMD GPUs.\n'; fi
  if [[ -v 'selected[numlock]' ]]; then printf 'Rebuilding all initramfs images. Have a recovery boot option ready.\n'; fi
  sudo /usr/bin/python3 -I installer/system.py install "${system_picks[@]}"
fi

tool_picks=()
tags=()
for feature in "${!selected[@]}"; do
  case "$feature" in
    bash-customs|starship|ghostty-style|copyq-settings|flameshot-settings|mousepad-settings) tool_picks+=("$feature") ;;
    copyq|flameshot) tool_picks+=("$feature"); tags+=("$feature") ;;
    ghostty|vscode) tags+=("$feature-bindings") ;;
    readline|thunar) tags+=("$feature") ;;
  esac
done
if (( ${#tool_picks[@]} )); then
  /usr/bin/python3 -I installer/toolset.py install "${tool_picks[@]}"
fi

if [[ -v 'selected[bitwarden-desktop]' ]]; then
  if [[ ! -x /opt/Bitwarden/bitwarden || ! -x /opt/Bitwarden/bitwarden-app ]]; then
    unset 'selected[bitwarden-desktop]'
    failed+=("bitwarden-desktop: Bitwarden desktop launcher is missing")
  else
    config="${XDG_CONFIG_HOME:-$HOME/.config}"
    data="${XDG_DATA_HOME:-$HOME/.local/share}"
    install -D -C -m 0644 --backup=numbered \
      workstation-toolset/bitwarden/bitwarden.desktop \
      "$data/applications/bitwarden.desktop"
    install -D -C -m 0755 --backup=numbered \
      workstation-toolset/bitwarden/fw16-bitwarden-autostart \
      "$HOME/.local/bin/fw16-bitwarden-autostart"
    install -D -C -m 0644 --backup=numbered \
      workstation-toolset/bitwarden/fw16-bitwarden-autostart.service \
      "$config/systemd/user/fw16-bitwarden-autostart.service"
    install -D -C -m 0644 --backup=numbered \
      workstation-toolset/bitwarden/fw16-bitwarden-autostart.path \
      "$config/systemd/user/fw16-bitwarden-autostart.path"
    install -d "$config/autostart"
    "$HOME/.local/bin/fw16-bitwarden-autostart"
    if systemctl --user daemon-reload && \
       systemctl --user enable --now fw16-bitwarden-autostart.path && \
       systemctl --user is-enabled --quiet fw16-bitwarden-autostart.path && \
       systemctl --user is-active --quiet fw16-bitwarden-autostart.path; then
      printf 'Verified fw16-bitwarden-autostart.path\n'
    else
      unset 'selected[bitwarden-desktop]'
      failed+=("bitwarden-desktop: XWayland launcher watcher was not enabled or active")
    fi
  fi
fi

if [[ -v 'selected[copyq-settings]' ]]; then
  if systemctl --user daemon-reload && \
     systemctl --user enable --now ydotool.service && \
     systemctl --user is-enabled --quiet ydotool.service && \
     systemctl --user is-active --quiet ydotool.service; then
    printf 'Verified ydotool.service\n'
  else
    unset 'selected[copyq-settings]'
    failed+=("copyq-settings: ydotool.service was not enabled or active")
  fi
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
  ansible-playbook -i localhost, -e ansible_python_interpreter=/usr/bin/python3 ansible/workstation.yml --tags "$tag_list"
fi
if [[ -v 'selected[thunar]' ]]; then
  /usr/bin/python3 -B -m installer.thunar install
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
  gnome-extensions enable mission-ws@geraldhofbauer.net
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
if [[ -v 'selected[theme]' ]]; then
  if ! gnome-extensions enable user-theme@gnome-shell-extensions.gcampax.github.com 2>/dev/null; then
    printf 'Enable User Themes after logging out and back in if the Shell theme does not apply.\n'
  fi
fi
if [[ -v 'selected[global-menu]' ]]; then
  if gnome-extensions list --enabled | grep -Fqx global-menu@unmade.space; then
    gnome-extensions disable global-menu@unmade.space
    for _ in {1..50}; do
      gnome-extensions list --enabled | grep -Fqx global-menu@unmade.space || break
      sleep 0.1
    done
  fi
  gnome-extensions enable global-menu@unmade.space
fi
if [[ -v 'selected[multimonitor-bar]' ]]; then
  gnome-extensions enable multi-monitors-bar@frederykabryan
  data="${XDG_DATA_HOME:-$HOME/.local/share}"
  schemas="$data/gnome-shell/extensions/multi-monitors-bar@frederykabryan/schemas"
  if [[ ! -d $schemas ]]; then
    schemas=/usr/share/gnome-shell/extensions/multi-monitors-bar@frederykabryan/schemas
  fi
  if [[ -d $schemas ]]; then
    gsettings --schemadir "$schemas" set \
      org.gnome.shell.extensions.multi-monitors-bar force-workspaces-on-all-displays false
  fi
  gsettings set org.gnome.mutter workspaces-only-on-primary true
fi
if [[ -v 'selected[vitals]' ]]; then
  dconf load /org/gnome/ < fw16-power-mgmt/vitals/preferences.ini
  gnome-extensions enable Vitals@CoreCoding.com
fi
if [[ -v 'selected[legacy-preferences]' ]]; then
  bash "$prefs/apply.sh"
fi

# Run the input remapper after the desktop preset and all other Ansible tasks.
if [[ -v 'selected[xremap]' ]]; then
  if /usr/bin/python3 -B -m installer.xremap; then
    printf 'Verified xremap.service\n'
  else
    status=$?
    unset 'selected[xremap]'
    if (( status == 2 )); then
      skipped+=("xremap: keyboard access declined")
    else
      failed+=("xremap: installation or service verification failed")
    fi
  fi
fi
/usr/bin/python3 -B -m installer.prepare --verify "${!selected[@]}"
finished=true
trap - ERR
if [[ -v 'selected[panel-replay]' || -v 'selected[touchpad-recovery]' || -v 'selected[sleep]' || -v 'selected[numlock]' || -v 'selected[boot-lighting]' || -v 'selected[boot-brightness]' ]]; then
  printf 'Boot and lid policy changes take effect after a reboot.\n'
fi
if (( ${#failed[@]} || ! ${#selected[@]} )); then exit 1; fi
