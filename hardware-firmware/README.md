# Hardware and Firmware

Choose hardware diagnostics, two device workarounds, [keyboard and numpad lighting](../docs/setup.md#keyboard-backlight) and [LUKS Num Keypad](../docs/setup.md#luks-num-keypad) independently. These features configure Linux on the Framework Laptop 16. They do not flash firmware.

| Feature | Installer name | Effect |
| --- | --- | --- |
| [Driver diagnostics](fw16-driver-snapshot) | `driver-snapshot` | Installs a read-only diagnostic command. |
| [Panel Replay and PSR](display-replay.md) | `panel-replay` | Updates GRUB to work around internal display flicker. |
| [Touchpad recovery](touchpad-i2c-hid/README.md) | `touchpad-recovery` | Enables a boot-time check for the PIXA3854 touchpad. |
| [LUKS Num Keypad](luks-numlock/) | `numlock` | Adds [setleds](luks-numlock/hooks/) and an [early boot hook](luks-numlock/init-premount/) to enable Num Lock before disk unlock. Rebuilds initramfs. |
| [Fingerprint authentication](#fingerprint-authentication) | `fingerprint-auth` | Installs fprintd and enables PAM fingerprint authentication with password fallback for sudo, login and Bitwarden system unlock. Opt-in. |
| [Keyboard idle backlight](kb-backlight/fw16-backlight-idle) | `idle-lighting` | Starts a breathing effect, turns off both lights while idle and restores lighting on activity. |
| [Keyboard boot backlight](kb-backlight/fw16-backlight-sync) | `boot-lighting` | Synchronizes both input modules at startup. |
| [Shutdown backlight](kb-backlight/fw16-before-bootloader) | `shutdown-lighting` | Adds reboot and power-off helpers for steady lighting before shutdown. |

Run `bash install.sh hardware-firmware` to preview all features. For just the three lighting features, use `bash install.sh kb-backlight --check` to verify access to both input modules through `qmk_hid`. The legacy names `drivers-patches` and `luks-numlock` still select their original sets.

## Fingerprint authentication

The opt-in `fingerprint-auth` feature installs `fprintd`, `libfprint-2-2`, `libfprint-2-tod1` and `libpam-fprintd`, enables the `fprintd` PAM profile with password fallback, and checks the Goodix fingerprint reader. It does not store fingerprint data in the repository. The root helper snapshots `/etc/pam.d/common-*` and `/var/lib/pam/*` before enabling the profile, so `bash install.sh --uninstall fingerprint-auth --apply` restores the previous PAM configuration.

```bash
bash install.sh fingerprint-auth --check
bash install.sh fingerprint-auth --apply
fprintd-list "$USER"
fprintd-enroll
fprintd-verify
```

Enroll a finger after the packages are installed; each prompt requires touching the reader. `fprintd-list "$USER"` is read-only. On a fingerprint-login session, GNOME may leave the login keyring locked because PAM has no password to unlock it; enter the password once or unlock the keyring before using apps that need Secret Service. The feature is physical-hardware only and is excluded from `--all`; select it explicitly or as part of `hardware-firmware`.

## Device workarounds

**Reference laptop** — Framework Laptop 16 (`Phoenix1`, Radeon 780M, `1002:15bf`), BOE `0x0bc9` internal panel, PIXA3854 I2C-HID touchpad (`093A:0274`), Ubuntu 26.04.1 LTS, GNOME on Wayland, Mesa 26.2.4, `linux-firmware` 20260319.

| Patch | Symptom | Workaround | Status on reference laptop |
| --- | --- | --- | --- |
| [Display Panel Replay](display-replay.md) | Rare, fraction-of-a-second stripes, color, or flicker on the internal panel | `amdgpu.dcdebugmask=0x410` in GRUB | Applied to `/etc/default/grub.d/99-fw16-amdgpu-dcdebugmask.cfg` and `update-grub`; verified `dcdebugmask=1040`, `replay_capability: Driver support: no` after reboot on Dec 25, 2026 |
| [Touchpad I2C-HID](touchpad-i2c-hid/README.md) | Touchpad sometimes missing on boot (`failed to fetch HID descriptor: -121`), fixed by a restart | Optional delayed rebind of `i2c-PIXA3854:00` on `i2c_hid_acpi` | Failure captured in the Dec 25, 2026 18:19 boot; working after restart at 18:21; recovery unit installed and enabled |

## Upstream status: kernel bugs, workaround only

Neither issue has a mainline fix in the kernel running on this laptop (Ubuntu 26.04.1, `7.0.0-22-generic`); both are mitigated rather than cured:

- **Display** — AMD DMCUB firmware bug on DCN 3.14 (Phoenix / Radeon 780M) during Panel Replay selective updates, tracked as [drm/amd#5087](https://gitlab.freedesktop.org/drm/amd/-/issues/5087). Patches have been proposed upstream, but [Framework's Linux workaround](https://knowledgebase.frame.work/psr-display-flicker-workaround-for-linux-SJTKb7VMl) is still `amdgpu.dcdebugmask=0x410`, which disables PSR and Panel Replay at a small idle-power cost.
- **Touchpad** — early-boot I2C-HID probe race on AMD `AMDI0010:03` / `i2c_hid_acpi`, tracked as [Kernel Bugzilla 218836](https://bugzilla.kernel.org/show_bug.cgi?id=218836) (status `NEW` since May 2024) and still reported on 7.0.x in [Framework issue #293](https://github.com/FrameworkComputer/SoftwareFirmwareIssueTracker/issues/293). Delaying or rebinding the driver is the workaround.

A future kernel may fix either one; the rollback steps in each sub-README let you re-test without the workaround.

## Diagnostics

Run the read-only snapshot to check both patches at once. It uses `sudo -n` for debugfs when available and prints no process command lines.

```bash
bash hardware-firmware/fw16-driver-snapshot
```

The snapshot reports:

- kernel, Mesa, and AMD firmware versions
- GPU PCI ID, `amdgpu.dcdebugmask`, and `amdgpu.dcfeaturemask`
- active Mutter mode and VRR state, PSR/Panel Replay capabilities and state
- counts of `gfxhub page fault`, ring timeout, and GPU reset events in the current boot
- touchpad I2C-HID device, driver binding, HID input nodes, and `-121` errors in the current boot
- whether VS Code hardware acceleration is disabled

## Applying the boot parameter

The display patch requires a reboot. On Ubuntu with GRUB, use a drop-in rather than editing `/etc/default/grub`:

```bash
sudo install -m 0644 hardware-firmware/grub.d/99-fw16-amdgpu-dcdebugmask.cfg \
  /etc/default/grub.d/99-fw16-amdgpu-dcdebugmask.cfg
sudo update-grub
sudo reboot
```

Preview without changing the boot config with `sudo grub-mkconfig -o /tmp/opencode/fw16-grub-preview.cfg` and inspect the `linux` lines. Revert by removing the drop-in, running `sudo update-grub`, and rebooting.

## Service pack installer

From the repository root, use `bash install.sh driver-snapshot --apply` to install the diagnostic command in `~/.local/bin`. Choose a workaround only if you encounter its symptom.

```bash
bash install.sh panel-replay --check
bash install.sh touchpad-recovery --check
```

Replace `--check` with `--apply` to install the selected fix. The display option regenerates GRUB. The touchpad option enables the service for next boot without rebinding the device during installation. To restore the original state, use `bash install.sh --uninstall FEATURE --apply` with the same feature name.

## Scope and boundaries

- The global selection includes diagnostics, LUKS Num Keypad and all three lighting features. Selecting the entire `hardware-firmware` module explicitly selects both workarounds too.
- `amdgpu.dcdebugmask` applies to all AMD GPUs on the machine; on this laptop the internal eDP panel is the affected display.
- The [display recovery](../fw16-power-mgmt/display-recovery/) sleep hook still uses the 60 Hz → 165 Hz VRR nudge after hibernate. That is a separate resume workaround and can be kept alongside these patches.
- Keep raw kernel logs and diagnostic output local; journal lines can include process identifiers and arguments.
