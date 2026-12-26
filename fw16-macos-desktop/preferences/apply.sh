#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jordi Bericat
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
backup_dir="${XDG_CONFIG_HOME:-$HOME/.config}"
backup_file="$backup_dir/fw16-gnome-3-tweaks-backup-$(date +%Y%m%d-%H%M%S).ini"

mkdir -p "$backup_dir"
dconf dump /org/gnome/ > "$backup_file"

dconf load /org/gnome/ < "$script_dir/gnome-3-tweaks.ini"
python3 "$script_dir/extension-snapshot.py" | dconf load /org/gnome/

printf 'Applied GNOME preferences and extensions.\n'
printf 'Previous settings saved to %s\n' "$backup_file"
printf 'Log out and back in if any change is not visible immediately.\n'
