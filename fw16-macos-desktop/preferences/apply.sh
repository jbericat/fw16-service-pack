#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
backup_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
backup_file="$backup_dir/fw16-gnome-3-tweaks-backup-$(date +%Y%m%d-%H%M%S).ini"

mkdir -p "$backup_dir"
dconf dump /org/gnome/ > "$backup_file"

for snapshot in gnome-3-tweaks.ini gnome-extensions.ini; do
  dconf load /org/gnome/ < "$script_dir/$snapshot"
done

printf 'Applied GNOME preferences and extensions.\n'
printf 'Previous settings saved to %s\n' "$backup_file"
printf 'Log out and back in if any change is not visible immediately.\n'
