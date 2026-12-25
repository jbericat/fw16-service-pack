# Setup and recovery notes

The paths below describe the recovered configuration. Review each component before enabling it on a fresh install.

## System services

Power-management scripts go in `/usr/local/sbin/` and system units in `/etc/systemd/system/`. Review the desktop account `desktop-user` and hardware paths used by the profile script. It sets performance and 100% brightness on AC, balanced and 60% above 25% battery, and power saver and 40% at or below 25%.

## User services

User scripts go in `~/.local/bin/` and units in `~/.config/systemd/user/`. Reload user units with `systemctl --user daemon-reload`. Test each unit from a GNOME session before enabling it at login.

## Keyboard backlight

Place the boot sync and shutdown helpers in `/usr/local/sbin/`, the boot unit in `/etc/systemd/system/`, and its defaults in `/etc/default/fw16-backlight`. The idle helper uses the user-service layout above. The system helpers expect `qmk_hid` in `/usr/local/bin/` and the user helper finds it via PATH. Recover the dependency source and installation instructions for a fresh setup. The keyboard and numpad use PIDs `0012` and `0014` under vendor `32ac`. The 2026 notes record firmware revision 0.31 for both modules and BIOS 04.04.

## Mac keyboard map

The two keyd variants both match all devices. Compare them and choose or scope a single mapping before installing it in `/etc/keyd/`. Verify shortcuts with the internal keyboard and any external keyboard. The [VIA layout backups](../mac-input-map/keyboard/layout-backups/) are available. The custom firmware source and flashing procedure still need recovery. The old `desktop-user/kb-map` checkout contained only a starter README.

The [Ubuntu 24.04 Wayland xremap notes](../mac-input-map/keyboard/xremap-wayland-notes.md) were recovered from the local devops-lab checkout. They document an earlier shortcut-only experiment and need validation on Ubuntu 26.04. Test one remapper at a time. Review the historical udev rules before using them because they grant access across input devices.

The [legacy Ubuntu/Xfce playbook](https://github.com/jbericat/devops-lab/blob/a80cfa41/linux/deploy-ubuntu/custom-workstation.yml) and its desktop settings are a reference for a future workstation bootstrap.

## Sleep and resume

The lid policy goes in `/etc/systemd/logind.conf.d/` and the delay in `/etc/systemd/sleep.conf.d/`. Confirm swap, resume, and resume-image encryption before relying on hibernate. Historical notes recorded a plain swap partition and an overnight suspend sample of about 1.14 W.

The installed Wi-Fi and display mode nudge hooks go in `/usr/lib/systemd/system-sleep/`. The mode nudge hook is named `fw16-display-mode-nudge` there and calls the same-named tool in `/usr/local/sbin/`. Check the desktop account and panel modes it expects. The other display recovery hook is a historical experiment. Test one display workaround at a time.

## LUKS Num Lock

The build hook goes in `/etc/initramfs-tools/hooks/` and the early boot hook in `/etc/initramfs-tools/scripts/init-premount/`. Both need execute permission. Verify recovery options before rebuilding initramfs, then check Num Lock at the next unlock prompt.

## GNOME 3 tweaks

The snapshot in `gnome-3-tweaks/gnome-3-tweaks.ini` captures the current top-bar clock and battery details, window button placement, calendar week numbers, edge tiling, notifications, search providers, fonts, accessibility, and the Nautilus location entry. The companion `gnome-3-tweaks/gnome-extensions.ini` captures the enabled and disabled GNOME extensions and their settings. Review the values in [the component guide](../gnome-3-tweaks/README.md#extensions) before applying them. Run `gnome-3-tweaks/apply.sh` as your desktop user to save a `dconf` backup and load both snapshots, or run `ansible-playbook ansible/workstation.yml --tags gnome-3-tweaks`. Extensions must be installed first. Log out and back in if a change does not appear immediately.

## Power diagnostics

Run `bash power-diagnostics/power-ai-snapshot` before and after a timed sleep test. Compare battery energy in Wh over the elapsed hours and check the sleep and wake timestamps in the journal. Keep raw logs and browser profiles in local storage.
