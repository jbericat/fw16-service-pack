#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

modules=(fw16-power-mgmt kb-backlight mac-input-map fw16-macos-desktop)
declare -A descriptions=(
  [fw16-power-mgmt]='Install GNOME idle dimming and the power snapshot command'
  [kb-backlight]='Install the keyboard and numpad idle lighting service'
  [mac-input-map]='Apply macOS-style terminal and pointer settings'
  [fw16-macos-desktop]='Apply macOS-style GNOME desktop and extensions'
  [gnome-3-tweaks]='Apply GNOME Shell and extension preferences'
)
declare -A selected=()

usage() {
  printf 'Usage: %s [--all | MODULE ...] [--apply]\n' "${0##*/}"
  printf 'With no arguments, open the interactive checklist. Named selections preview by default.\n\n'
  for module in "${modules[@]}"; do
    printf '  %-21s %s\n' "$module" "${descriptions[$module]}"
  done
  printf '\nSee docs/setup.md for manual boot and hibernate configuration.\n'
}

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

interactive=false
apply=false
all=false

if (( $# == 0 )); then
  interactive=true
  require_commands whiptail
  [[ -t 0 && -t 1 ]] || fail 'Use --all or pass module names when running outside a terminal.'
  entries=(all 'Select all installable defaults' OFF)
  for module in "${modules[@]}"; do
    entries+=("$module" "${descriptions[$module]}" OFF)
  done
  if ! choices=$(whiptail --title 'Framework 16 Service Pack' --separate-output \
    --checklist 'Use Space to select modules and Enter to review.' 17 78 7 \
    "${entries[@]}" 3>&1 1>&2 2>&3); then
    exit 0
  fi
  mapfile -t picks <<< "$choices"
  [[ -n "$choices" ]] || exit 0
  set -- "${picks[@]}"
fi

for argument in "$@"; do
  case "$argument" in
    --help|-h) usage; exit 0 ;;
    --apply) apply=true ;;
    --all|all) all=true ;;
    *)
      [[ -v 'descriptions[$argument]' ]] || fail "Unknown module or option: $argument"
      selected[$argument]=1
      ;;
  esac
done
if "$all"; then
  for module in "${modules[@]}"; do
    selected[$module]=1
  done
fi
(( ${#selected[@]} > 0 )) || fail 'Select at least one module or use --all.'

# Support the former preferences-only CLI selection.
if [[ -v 'selected[fw16-macos-desktop]' ]]; then
  unset 'selected[gnome-3-tweaks]'
elif [[ -v 'selected[gnome-3-tweaks]' ]]; then
  modules+=(gnome-3-tweaks)
fi

plan=()
for module in "${modules[@]}"; do
  if [[ -v 'selected[$module]' ]]; then
    plan+=("$module — ${descriptions[$module]}")
  fi
done
if "$interactive"; then
  summary=$(printf '%s\n' "${plan[@]}")
  if ! whiptail --title 'Review installation' --defaultno --yesno "$summary" 16 78; then
    exit 0
  fi
  apply=true
fi
printf '%s\n' "${plan[@]}"
"$apply" || exit 0

[[ $EUID -ne 0 ]] || fail 'Run as your logged-in GNOME desktop user.'
[[ $(< /sys/class/dmi/id/sys_vendor) == Framework && $(< /sys/class/dmi/id/product_name) == 'Laptop 16'* ]] ||
  fail 'This installer expects a Framework Laptop 16.'
require_commands gnome-extensions dconf systemctl
extensions=$(gnome-extensions list) || fail 'Run from your logged-in GNOME desktop session.'
systemctl --user show-environment >/dev/null || fail 'The systemd user manager is unavailable.'

if [[ -v 'selected[fw16-power-mgmt]' ]]; then
  require_commands powerprofilesctl upower gdbus gsettings
fi
if [[ -v 'selected[kb-backlight]' ]]; then
  require_commands qmk_hid gdbus
  qmk_hid -l >/dev/null || fail 'Verify that qmk_hid can access the Framework input modules.'
fi
if [[ -v 'selected[mac-input-map]' || -v 'selected[fw16-macos-desktop]' ]]; then
  require_commands ansible-playbook
fi
if [[ -v 'selected[mac-input-map]' ]]; then
  [[ -x "$HOME/.local/bin/xremap" && -f "$HOME/.config/ghostty/config.ghostty" && -d "$HOME/.config/Code/User" ]] ||
    fail 'Set up the GNOME xremap binary, Ghostty config, and VS Code user directory first.'
fi
if [[ -v 'selected[fw16-macos-desktop]' ]]; then
  grep -Fxq 'arcmenu@arcmenu.com' <<< "$extensions" || fail 'Install the ArcMenu GNOME extension first.'
fi
if [[ -v 'selected[fw16-macos-desktop]' || -v 'selected[gnome-3-tweaks]' ]]; then
  grep -Fxq 'mission-ws@geraldhofbauer.net' <<< "$extensions" || fail 'Install the Mission WS GNOME extension first.'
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

if [[ -v 'selected[mac-input-map]' || -v 'selected[fw16-macos-desktop]' ]]; then
  backup_dir="${XDG_STATE_HOME:-$HOME/.local/state}/fw16-service-pack"
  mkdir -p "$backup_dir"
  backup=$(mktemp "$backup_dir/gnome-XXXXXXXX.ini")
  dconf dump /org/gnome/ > "$backup"
  printf 'Saved GNOME settings to %s\n' "$backup"
fi

for module in "${modules[@]}"; do
  [[ -v 'selected[$module]' ]] || continue
  printf '\nApplying %s\n' "$module"
  case "$module" in
    fw16-power-mgmt)
      install -D -C -m 0755 --backup=numbered fw16-power-mgmt/power-diagnostics/power-ai-snapshot "$HOME/.local/bin/power-ai-snapshot"
      install_user_unit fw16-power-mgmt/display-idle-dim fw16-display-idle-dim
      ;;
    kb-backlight)
      install_user_unit kb-backlight fw16-backlight-idle
      ;;
    mac-input-map)
      ansible-playbook ansible/workstation.yml --tags terminal
      dconf load /org/gnome/desktop/peripherals/ < mac-input-map/mouse-touchpad/gnome-peripherals.ini
      ;;
    fw16-macos-desktop)
      ansible-playbook ansible/workstation.yml --tags gnome,gnome-3-tweaks
      ;;
    gnome-3-tweaks)
      bash fw16-macos-desktop/preferences/apply.sh
      ;;
  esac
done
