# Setup and recovery notes

The paths below describe the recovered configuration. Review each component before enabling it on a fresh install.

## System changes and recovery

Run `bash install.sh --help` for names and `bash install.sh FEATURE --check` for a read-only prerequisite check. Apply only from a trusted checkout. The installer runs the system helper with sudo and keeps desktop tasks under your login.

The first install records file contents, owner, group, mode and service enablement under `/var/lib/fw16-service-pack/`. A failed system batch attempts to restore its previous files and unit settings. An interrupted batch leaves `pending.json` for recovery on the next privileged run. Keep this directory until recovery completes. The backups exclude ACLs, extended attributes, runtime changes such as brightness, and full boot images. Back up the machine and have a working recovery boot option before changing boot settings.

Use `bash install.sh --uninstall FEATURE --apply` for a system feature. Restoring `panel-replay` regenerates GRUB and restoring `numlock` rebuilds initramfs. Reboot when ready and verify the result. User services, desktop settings and application files have separate recovery steps in the [main guide](../README.md#verification-and-recovery).

## Power management

See the [power-management guide](../fw16-power-mgmt/README.md) for system units, sleep policy, wake hooks, and diagnostics.

## User services

User scripts go in `~/.local/bin/` and units in `~/.config/systemd/user/`. Reload user units with `systemctl --user daemon-reload`. Test each unit from a GNOME session before enabling it at login.

## Keyboard backlight

Under [Hardware and Firmware](../hardware-firmware/README.md), select `idle-lighting` for the user service, `boot-lighting` for startup or `shutdown-lighting` for the optional `fw16-reboot` and `fw16-poweroff` commands. Normal desktop power actions remain unchanged. The installer places the boot sync and shutdown helpers in `/usr/local/sbin/`, the boot unit in `/etc/systemd/system/`, and its defaults in `/etc/default/fw16-backlight`. The idle helper uses the user-service layout above. The system helpers expect `qmk_hid` in `/usr/local/bin/` and the user helper finds it via PATH. The installer can fetch the pinned [Framework qmk_hid](https://github.com/FrameworkComputer/qmk_hid/releases/tag/v0.1.11) binary if missing. The keyboard and numpad use PIDs `0012` and `0014` under vendor `32ac`. The 2026 notes record firmware revision 0.31 for both modules and BIOS 04.04.

## Device access

If device access is missing, the interactive installer asks separately before creating either of these persistent rules in `/etc/udev/rules.d/`. Declining leaves permissions unchanged. Noninteractive runs skip features that require a new grant.

- [71-fw16-xremap.rules](../installer/71-fw16-xremap.rules) lets applications in the active local session read keyboard events and inject input through `/dev/uinput`. This includes sensitive keystrokes. Only approve it on a trusted machine.
- [71-fw16-qmk.rules](../installer/71-fw16-qmk.rules) grants the active local session HID access to the supported Framework keyboard and numpad.

The xremap step runs last. It waits for the GNOME extension to become active and checks that the user service is enabled and running. If setup fails after granting access, it attempts to remove the new rule and restore the previous access permissions on the original device nodes. An existing rule is left alone. Check `systemctl --user status xremap.service` after a retry.

These rules apply to any user occupying the active local seat. They persist separately from system feature backups. To revoke access, disable the relevant user service, remove only the rule you approved and reboot. Downloaded tools, packages and GNOME extensions also remain installed after system feature restoration.

## macOS-style input map

The two keyd variants both match all devices. Compare them and choose or scope a single mapping before installing it in `/etc/keyd/`. Verify shortcuts with the internal keyboard and any external keyboard. The [VIA layout backups](../mac-input-map/keyboard/layout-backups/) are available. The custom firmware source and flashing procedure still need recovery. The old `desktop-user/kb-map` checkout contained only a starter README.

The [Ubuntu 24.04 Wayland xremap notes](../mac-input-map/keyboard/xremap-wayland-notes.md) were recovered from the local devops-lab checkout. They document an earlier shortcut-only experiment and need validation on Ubuntu 26.04. Test one remapper at a time. Review the historical udev rules before using them because they grant access across input devices.

The [legacy Ubuntu/Xfce playbook](https://github.com/jbericat/devops-lab/blob/a80cfa41/linux/deploy-ubuntu/custom-workstation.yml) and its desktop settings are a reference for a future workstation bootstrap.

## LUKS Num Keypad

Choose `numlock` to install both hooks together. The installer calls `update-initramfs -u -k all` and checks rebuilt images for the early hook and `setleds`. The build hook goes in `/etc/initramfs-tools/hooks/` and the early boot hook in `/etc/initramfs-tools/scripts/init-premount/`. Both need execute permission. Verify recovery options before rebuilding initramfs, then check Num Lock at the next unlock prompt.

## macOS-style GNOME desktop

Review the [desktop shortcuts](../fw16-macos-desktop/README.md) and [extension settings](../fw16-macos-desktop/preferences/README.md#extensions). Run `bash install.sh fw16-macos-desktop --apply` as your desktop user. The installer backs up GNOME before applying both parts. Log out and back in if changes do not appear immediately.
