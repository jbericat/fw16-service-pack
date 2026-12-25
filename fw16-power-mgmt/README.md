# Framework 16 power management

This module groups the Framework 16 power, display, and sleep components. Use separate system and user units so each can be inspected, restarted, or disabled independently. The display session and system power manager have different permissions and lifecycles. Sleep policy belongs in systemd drop-ins, and diagnostics run on demand.

| Submodule | Implementation and installed location | Reference laptop |
| --- | --- | --- |
| [Power profiles](power-profiles/) | System units in `/etc/systemd/system/` with helpers in `/usr/local/sbin/`. Automatic profile selection is a long-running service. Startup brightness is a separate one-shot. | Both enabled. The automatic service is inactive. The brightness one-shot completed successfully at boot. |
| [Display idle dimming](display-idle-dim/) | GNOME user service in `~/.config/systemd/user/` with its helper in `~/.local/bin/`. Dims on balanced or power-saver when GNOME idle dimming is enabled. | Enabled and running. |
| [Display recovery](display-recovery/) | A system sleep hook named `fw16-display-mode-nudge` in `/usr/lib/systemd/system-sleep/` queues a transient service. Its helper lives in `/usr/local/sbin/` and runs as the desktop user after wake. | The journal records a switch to 60 Hz and back to 165 Hz VRR after hibernate. The other recovery pair is historical. |
| [Hibernate Wi-Fi](hibernate-wifi/) | A hook in `/usr/lib/systemd/system-sleep/` uses NetworkManager to turn Wi-Fi off before the hibernate stage and back on after it. | Both actions appear in the journal for the last hibernate cycle. |
| [Sleep policy](sleep/) | Drop-ins in `/etc/systemd/logind.conf.d/` and `/etc/systemd/sleep.conf.d/`. Lid close selects suspend-then-hibernate with a two-hour delay, including on AC. | The journal records suspend, hibernate two hours later, and successful resume. |
| [Power diagnostics](power-diagnostics/) | Run the snapshot script when measuring battery drain or comparing power profiles. | Available in the checkout. |

The journal observations are from December 25, 2026, on Ubuntu 26.04 LTS. These observations describe the original configuration before installer templating. The automatic profile service needs a separate functional check before it can be treated as active. Its recovered policy sets performance and 100% brightness on AC, balanced and 60% above 25% battery, and power saver and 40% at or below 25%.

## Vitals

Use [Vitals](https://github.com/corecoding/Vitals) to watch battery power in watts alongside CPU frequency, CPU usage, memory usage, and Wi-Fi link quality. These five top-bar indicators match the active Vitals 86 configuration on the reference laptop. The sensor menu also has battery and GPU monitoring enabled.

Install Vitals separately. Enable Vitals in GNOME Extensions. To restore only its sensor preferences, run `bash install.sh vitals --apply` or select Vitals alone under Power management in the checklist. To restore them with the rest of the desktop, apply the [macOS-style GNOME desktop preset](../fw16-macos-desktop/README.md). It stores the [sensor settings](../fw16-macos-desktop/preferences/gnome-extensions.ini) alongside the other GNOME extension preferences.

## Configuration and recovery

Run `bash install.sh fw16-power-mgmt --check` from the repository root. Omit unavailable features by listing only the ones you want, for example `bash install.sh profiles boot-brightness idle-dim --apply`.

- The installer fills in the desktop UID and detected panel backlight. Use the installer for files containing `@DESKTOP_UID@` or `@BACKLIGHT@`. The profile service starts immediately and can change brightness and GNOME idle settings.
- Display recovery requires `python3-gi`, an active GNOME session and two refresh rates at the current resolution and scale. Try the native panel resolution if the check fails. The installer uses only the mode nudge pair. The older `fw16-display-recover` files remain for reference.
- The lid policy requires kernel hibernation support, active swap matching the resume device and a positive logind check. Test hibernation separately before enabling lid automation. Installing the policy leaves the current login session running. Reboot to pick up the policy.
- The display hook delegates its desktop work to a transient service because systemd freezes the user slice while sleep hooks run. The Wi-Fi hook talks to the system NetworkManager service. Keep wake handling independent of the GNOME idle loop. [systemd sleep service manual](https://www.freedesktop.org/software/systemd/man/latest/systemd-sleep.html)
- Verify swap, resume configuration, and resume-image encryption before relying on hibernate. To diagnose a real sleep cycle, compare the before and after battery energy in Wh over the elapsed time and review the journal timestamps.

```bash
systemctl status fw16-power-profile-auto.service fw16-screen-brightness-100.service
systemctl --user status fw16-display-idle-dim.service
journalctl -b -u systemd-suspend-then-hibernate.service
journalctl -b -t fw16-hibernate-wifi -t fw16-display-mode-nudge
bash fw16-power-mgmt/power-diagnostics/power-ai-snapshot
```

Keep raw diagnostic output local. It can contain process command lines.
