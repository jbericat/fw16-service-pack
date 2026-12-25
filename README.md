# Framework 16 Service Pack

Recovered Framework Laptop 16 tools and configuration from Ubuntu 26.04 with GNOME. Each tool has its own folder.

| Tool | Purpose | Status | Setup and dependencies |
| --- | --- | --- | --- |
| [Power management](power-mgmt/) | AC and battery profile switching and screen brightness | Installed files recovered | [System services](docs/setup.md#system-services). power-profiles-daemon, sysfs, GNOME |
| [Keyboard backlight](kb-backlight/) | Keyboard and numpad lighting. Solid when active, breathing after 10 seconds, off after another 20 | Installed files recovered | [Backlight setup](docs/setup.md#keyboard-backlight). qmk_hid, QMK/VIA, Mutter |
| [Mac keyboard map](mac-kbmap/README.md) | Four keys left of Space, hardware Fn/Ctrl swap, and Mac-style shortcuts | Dymo relabeling documented. VIA backups recovered. Live layout comparison pending | [Module README](mac-kbmap/README.md). VIA and Linux remapping |
| [Sleep policy](sleep/) | Lid-close suspend and timed hibernate | Installed drop-ins recovered. Drain and resume need retesting | [Sleep and resume](docs/setup.md#sleep-and-resume). systemd, hibernate support |
| [Display idle dimming](display-idle-dim/) | Dim on battery profiles and restore on activity | Installed user service recovered | [User services](docs/setup.md#user-services). GNOME/Mutter, power-profiles-daemon |
| [Display recovery](display-recovery/) | Restore the internal display after hibernate | Installed mode nudge and historical recovery scripts recovered | [Sleep and resume](docs/setup.md#sleep-and-resume). GNOME/Mutter |
| [Hibernate Wi-Fi](hibernate-wifi/) | Toggle Wi-Fi around hibernate | Installed hook recovered | [Sleep and resume](docs/setup.md#sleep-and-resume). NetworkManager |
| [LUKS Num Lock](luks-numlock/) | Enable Num Lock at the early boot unlock prompt | Both installed hooks recovered | [Initramfs setup](docs/setup.md#luks-num-lock). initramfs-tools, setleds |
| [Power diagnostics](power-diagnostics/) | Capture battery and system snapshots for comparisons | Snapshot script recovered | [Diagnostics](docs/setup.md#power-diagnostics). Bash, UPower, sysfs |
| [OpenLogi and pointer settings](openlogi/) | Mac-style MX Master 3S gestures and GNOME mouse and touchpad preferences | OpenLogi profile and desktop settings recovered | [Restore guide](openlogi/README.md#restore). OpenLogi, GNOME |
| [macOS-style GNOME desktop](fw16-macos-desktop/) | Spotlight-style Alt+Space, workspace shortcuts, bottom dock, and theme | Current settings captured | [Restore guide](fw16-macos-desktop/README.md#restore). GNOME, ArcMenu, Ubuntu Dock |
| [GNOME 3 tweaks](gnome-3-tweaks/) | Classic GNOME Shell tweaks and GNOME extension settings | Current settings captured | [Apply guide](gnome-3-tweaks/README.md). GNOME, dconf |

Track firmware, original Codex session recovery, and rebuild validation in issue #1.
