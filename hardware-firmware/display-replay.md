# Display Panel Replay patch

Diagnose intermittent visual miniglitches on the internal eDP panel and apply the AMD display-power workaround. This is part of the [Hardware and Firmware](README.md) module and does not change the installer, GNOME settings, sleep hooks, or idle dimming in the other modules.

**Reference laptop** — Framework Laptop 16 (Ryzen 7040 Series, Radeon 780M / `Phoenix1`, `1002:15bf`), BOE `0x0bc9` internal panel, Ubuntu 26.04.1 LTS, GNOME on Wayland, Mesa 26.2.4, `linux-firmware` 20260319.

## What was observed

On December 25, 2026, the running kernel was `7.0.0-22-generic` with Mesa `26.2.4` and `amdgpu.dcdebugmask=0`. The internal panel was at `2560x1600@165.000+vrr` (VRR 60–165 Hz). Debugfs reported:

| Debugfs file | Value | Meaning |
| --- | --- | --- |
| `eDP-1/replay_capability` | Sink yes, Driver yes, Config yes | Panel Replay is enabled |
| `eDP-1/replay_state` | 64 (74 later) | Non-zero and changing, so the Replay state machine is active |
| `eDP-1/psr_capability` | Sink yes, Driver no | Classic PSR is already disabled in this kernel |

Two different failure modes can produce brief visual artifacts on this hardware:

1. **Panel Replay / PSR refresh-state transitions** — the AMD Display Core (DMCUB) and the compositor occasionally fail to negotiate a static-to-animated transition cleanly, producing a fraction-of-a-second stripe, color, or flicker artifact on the internal panel. Upstream this is tracked as [drm/amd#5087](https://gitlab.freedesktop.org/drm/amd/-/issues/5087) (DMCUB selective-update artifacts on DCN 3.14 / Phoenix). Framework documents a workaround for Ryzen 7040 / AI 300 in [PSR Display Flicker Workaround for Linux](https://knowledgebase.frame.work/psr-display-flicker-workaround-for-linux-SJTKb7VMl): `amdgpu.dcdebugmask=0x410` disables PSR (`0x10`) and Panel Replay (`0x400`). `amdgpu.dcdebugmask=0x10` alone disables PSR only and does **not** disable Panel Replay. There is no mainline fix in kernel `7.0.0-22-generic`.
2. **GPU gfx ring page fault / reset** — a separate, heavier event that freezes or flashes the whole desktop for about two seconds. The kernel log on this laptop recorded an `[gfxhub] page fault` with `PERMISSION_FAULTS: 0x3` from the VS Code `code` GPU process, followed by `ring gfx_0.0.0 timeout`, `Dumping IP State`, a devcoredump, and `device wedged, but recovered through reset`. This signature is a known Electron/Chromium GPU-acceleration issue on AMD iGPUs ([microsoft/vscode#238088](https://github.com/microsoft/vscode/issues/238088)); it is not caused by Panel Replay.

Start with the kernel parameter for the frequent, brief miniglitches. If the diagnostics still show `page fault` / `ring ... timeout` events, treat the GPU-accelerated app separately.

## Diagnostics

Run the read-only snapshot before and after a change. It prints driver versions, the active mode and VRR state, PSR/Panel Replay capabilities (using `sudo -n` for debugfs when available), and counts of GPU fault events in the current boot. It does not print process command lines.

```bash
bash hardware-firmware/fw16-driver-snapshot
```

A `page fault` followed by `ring gfx_0.0.0 timeout` and `device wedged, but recovered through reset` points to an accelerated application. Rare artifacts with no kernel fault lines, while `replay_capability` reports `Driver support: yes`, point to Panel Replay.

## Workaround: disable PSR and Panel Replay

The parameter must be set at boot, so a reboot is required. On Ubuntu with GRUB, add a drop-in rather than editing `/etc/default/grub`:

```bash
echo 'GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT amdgpu.dcdebugmask=0x410"' \
  | sudo tee /etc/default/grub.d/99-fw16-amdgpu-dcdebugmask.cfg
sudo update-grub
sudo reboot
```

A ready-to-copy file is in [`grub.d/99-fw16-amdgpu-dcdebugmask.cfg`](grub.d/99-fw16-amdgpu-dcdebugmask.cfg). To preview without changing the boot config, run `sudo grub-mkconfig -o /tmp/opencode/fw16-grub-preview.cfg` and inspect the `linux` lines for `amdgpu.dcdebugmask=0x410`.

Verify after reboot:

```bash
cat /sys/module/amdgpu/parameters/dcdebugmask          # 1040 (0x410)
sudo cat /sys/kernel/debug/dri/*/eDP-1/replay_capability
bash hardware-firmware/fw16-driver-snapshot
```

`replay_capability` should report `Driver support: no`. Classic PSR (`0x10`) and Panel Replay (`0x400`) are both disabled.

**Trade-off:** the GPU can no longer use panel self-refresh for a static image, so idle power draw increases slightly. There is no effect on performance or maximum brightness.

**Rollback:**

```bash
sudo rm /etc/default/grub.d/99-fw16-amdgpu-dcdebugmask.cfg
sudo update-grub
sudo reboot
```

## Secondary check: VS Code GPU acceleration

If the snapshot still records `[gfxhub] page fault` events from `code` after disabling Panel Replay, disable hardware acceleration in VS Code by uncommenting this line in `~/.vscode/argv.json` and restarting VS Code:

```json
"disable-hardware-acceleration": true
```

Keep that application-level change separate from the kernel parameter so each can be tested on its own.

## Scope and boundaries

- This module only proposes a kernel boot parameter and read-only diagnostics. It does not install units, edit GNOME settings, or touch router/host infrastructure.
- `amdgpu.dcdebugmask` applies to all AMD GPUs on the machine; on this laptop the eDP panel is the affected display.
- The [display recovery](../fw16-power-mgmt/display-recovery/) sleep hook still uses the 60 Hz → 165 Hz VRR nudge after hibernate. That is a separate resume workaround and can be kept alongside this parameter.
- Keep raw kernel logs and diagnostic output local; journal lines can include process identifiers and arguments.
