#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

modules=(fw16-power-mgmt kb-backlight mac-input-map fw16-macos-desktop)
declare -A titles=(
  [fw16-power-mgmt]='Power management'
  [kb-backlight]='Keyboard backlight'
  [mac-input-map]='macOS-style input map'
  [fw16-macos-desktop]='macOS-style GNOME desktop'
)
declare -A features=(
  [fw16-power-mgmt]='idle-dim diagnostics'
  [kb-backlight]='idle-lighting'
  [mac-input-map]='readline ghostty vscode xremap mouse touchpad'
  [fw16-macos-desktop]='arcmenu workspaces dock shortcuts thunar copyq flameshot preferences extensions vitals'
)
declare -A labels=(
  [idle-dim]='Display idle dimming'
  [diagnostics]='Power diagnostics'
  [vitals]='Vitals sensor preferences'
  [idle-lighting]='Keyboard and numpad idle lighting'
  [readline]='Bash line editing and history'
  [ghostty]='Ghostty keybindings'
  [vscode]='VS Code keybindings'
  [xremap]='xremap shortcuts for apps, Thunar and browsers'
  [mouse]='Mouse preferences'
  [touchpad]='Touchpad preferences'
  [arcmenu]='ArcMenu and desktop search'
  [workspaces]='Activities, workspace and tiling shortcuts'
  [dock]='Dock, theme and cursor'
  [shortcuts]='Terminal, Settings and lock shortcuts'
  [thunar]='Thunar launcher'
  [copyq]='CopyQ launcher'
  [flameshot]='Flameshot launcher'
  [preferences]='Desktop, window and Files preferences'
  [extensions]='Replace GNOME extension lists (includes Mission WS)'
)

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
  printf 'Usage: %s [--all | MODULE | FEATURE ...] [--apply]\n' "${0##*/}"
  printf 'Open the checklist with no arguments. Named selections preview by default.\n'
  for module in "${modules[@]}"; do
    printf '\n%s  (%s)\n' "${titles[$module]}" "$module"
    for feature in ${features[$module]}; do
      printf '  %-16s %s\n' "$feature" "${labels[$feature]}"
    done
  done
  printf '\nSee docs/setup.md for manual boot and hibernate configuration.\n'
}

declare -A selected=()
interactive=false
apply=false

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

checklist() {
  whiptail --backtitle 'Framework 16 Service Pack' --title "$1" --notags \
    --separate-output --checklist "$2" 19 76 10 "${@:3}" 3>&1 1>&2 2>&3
}

choose_features() {
  local module feature choices state
  local -a chosen_modules=()
  local -a entries=(all 'All installable modules' OFF)
  for module in "${modules[@]}"; do
    entries+=("$module" "${titles[$module]}" OFF)
  done
  choices=$(checklist 'Modules' 'Space selects modules. Enter opens their feature lists.' "${entries[@]}") || exit 0
  [[ -n "$choices" ]] || exit 0
  for module in "${modules[@]}"; do
    if grep -Fxq -e all -e "$module" <<< "$choices"; then
      chosen_modules+=("$module")
      select_module "$module"
    fi
  done

  # The desktop preset includes Vitals. Offer it under Power when that menu is open.
  if grep -Fxq -e all -e fw16-power-mgmt <<< "$choices"; then
    features[fw16-power-mgmt]+=' vitals'
    features[fw16-macos-desktop]=${features[fw16-macos-desktop]// vitals/}
  fi
  for module in "${chosen_modules[@]}"; do
    entries=()
    for feature in ${features[$module]}; do
      state=OFF
      [[ -v 'selected[$feature]' ]] && state=ON
      entries+=("$feature" "${labels[$feature]}" "$state")
    done
    # The backlight module has only one installable feature.
    if (( ${#entries[@]} == 3 )); then
      continue
    fi
    choices=$(checklist "${titles[$module]}" 'Space toggles features. Enter continues. Cancel exits.' "${entries[@]}") || exit 0
    for feature in ${features[$module]}; do
      unset 'selected[$feature]'
    done
    while IFS= read -r feature; do
      [[ -z "$feature" ]] || selected[$feature]=1
    done <<< "$choices"
  done
}

if (( $# == 0 )); then
  interactive=true
  require_commands whiptail
  [[ -t 0 && -t 1 ]] || fail 'Use --all or pass module names when running outside a terminal.'
  choose_features
fi

for argument in "$@"; do
  case "$argument" in
    "") fail "Empty selection." ;;
    --help|-h) usage; exit 0 ;;
    --apply) apply=true ;;
    --all|all)
      for module in "${modules[@]}"; do select_module "$module"; done
      ;;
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
for module in "${modules[@]}"; do
  items=()
  for feature in ${features[$module]}; do
    if [[ -v 'selected[$feature]' ]]; then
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
if (( ${#plan[@]} == 0 )); then
  "$interactive" && exit 0
  fail 'Select at least one module or feature.'
fi
if "$interactive"; then
  if [[ -v 'selected[extensions]' ]]; then
    plan+=('This replaces your enabled and disabled GNOME extension lists.')
  fi
  summary=$(printf '%s\n' "${plan[@]}")
  whiptail --title 'Apply these features?' --defaultno --yesno "$summary" 19 76 || exit 0
  apply=true
fi
printf '%s\n' "${plan[@]}"
"$apply" || exit 0

[[ $EUID -ne 0 ]] || fail 'Run as your logged-in GNOME desktop user.'
[[ $(< /sys/class/dmi/id/sys_vendor) == Framework && $(< /sys/class/dmi/id/product_name) == 'Laptop 16'* ]] ||
  fail 'This installer expects a Framework Laptop 16.'

tags=()
needs_backup=false
for feature in "${!selected[@]}"; do
  case "$feature" in
    idle-dim) require_commands powerprofilesctl gdbus gsettings ;;
    diagnostics) require_commands powerprofilesctl upower ;;
    idle-lighting)
      require_commands qmk_hid gdbus
      qmk_hid -l >/dev/null || fail 'Verify that qmk_hid can access the Framework input modules.'
      ;;
    ghostty)
      [[ -f "$HOME/.config/ghostty/config.ghostty" ]] || fail 'Create your Ghostty config first.'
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
    grep -Fxq 'mission-ws@geraldhofbauer.net' <<< "$extensions" || fail 'Install the Mission WS GNOME extension first.'
  fi
  backup_dir="${XDG_STATE_HOME:-$HOME/.local/state}/fw16-service-pack"
  mkdir -p "$backup_dir"
  backup=$(mktemp "$backup_dir/gnome-XXXXXXXX.ini")
  dconf dump /org/gnome/ > "$backup"
  printf 'Saved GNOME settings to %s\n' "$backup"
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
}

if [[ -v 'selected[diagnostics]' ]]; then
  install -D -C -m 0755 --backup=numbered fw16-power-mgmt/power-diagnostics/power-ai-snapshot "$HOME/.local/bin/power-ai-snapshot"
fi
if [[ -v 'selected[idle-dim]' ]]; then
  install_user_unit fw16-power-mgmt/display-idle-dim fw16-display-idle-dim
fi
if [[ -v 'selected[idle-lighting]' ]]; then
  install_user_unit kb-backlight fw16-backlight-idle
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
  load_sections /org/gnome/ "$prefs/gnome-extensions.ini" 'shell|shell/extensions/(dash-in-panel|ding|hibernate-status-button)'
fi
if [[ -v 'selected[vitals]' ]]; then
  load_sections /org/gnome/ "$prefs/gnome-extensions.ini" shell/extensions/vitals
fi
if [[ -v 'selected[legacy-preferences]' ]]; then
  bash "$prefs/apply.sh"
fi
