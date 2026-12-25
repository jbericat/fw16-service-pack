# 🖥️ macOS-style Copy & Paste on Ubuntu 24.04 (Wayland)

## 1. 🎯 Goal

Make `⌘ + C / ⌘ + V` (Command key on a Mac keyboard, detected as `Left Alt`) behave like `Ctrl + C / Ctrl + V` system-wide — **without swapping keys globally or breaking terminal behavior**.

---

## 2. 🧩 Install xremap

Install `xremap`, a Wayland-compatible key remapper:

```bash
sudo apt install xremap
```

If it's not available in your distro:

```bash
mkdir -p ~/.local/bin
curl -L https://github.com/xremap/xremap/releases/latest/download/xremap-linux-x86_64   -o ~/.local/bin/xremap
chmod +x ~/.local/bin/xremap
```

---

## 3. 📁 Create the configuration file

Create this file:

```
~/.config/xremap/config.yml
```

With the following contents:

```yaml
keymap:
  - name: mac-like copy/paste only
    remap:
      Alt_L-c: C-c
      Alt_L-v: C-v
      Alt_L-x: C-x
      Alt_L-z: C-z
      Alt_L-a: C-a
```

This maps your **Left Alt key** (which is `⌘` on Mac) to act like `Ctrl` only for these common editing shortcuts.

---

## 4. ⚙️ Create a systemd user service

Create this file:

```
~/.local/share/systemd/user/xremap.service
```

With this content:

```ini
[Unit]
Description=Xremap key remapper
After=graphical-session.target
Wants=graphical-session.target

[Service]
Type=simple
ExecStart=%h/.local/bin/xremap --watch %h/.config/xremap/config.yml
Restart=on-failure

[Install]
WantedBy=default.target
```

Then enable and start it:

```bash
systemctl --user daemon-reload
systemctl --user enable --now xremap.service
```

---

## 5. 🔐 Grant access to input devices

Run the following to allow `xremap` access to input devices:

```bash
sudo tee /etc/udev/rules.d/90-xremap-input.rules >/dev/null <<'EOF'
KERNEL=="uinput", MODE="0660", GROUP="input"
KERNEL=="event*", MODE="0660", GROUP="input"
EOF

sudo udevadm control --reload
sudo udevadm trigger
sudo usermod -aG input "$USER"
sudo modprobe uinput
```

Then log out and log back in to apply the group changes.

---

## 6. ✅ Verify and debug

Check that the service is running:

```bash
systemctl --user status xremap.service --no-pager
```

To test it manually with debug logs:

```bash
RUST_LOG=debug xremap ~/.config/xremap/config.yml
```

Your `⌘` key should be recognized as `Alt_L`, and `⌘+C` should behave like `Ctrl+C`.

---

## 7. 🧠 Optional extras

To add more macOS-like shortcuts, extend your config:

```yaml
      Alt_L-w: C-w     # Close tab
      Alt_L-q: A-F4    # Close window
```

After editing the config, restart the service:

```bash
systemctl --user restart xremap.service
```

---

## 8. 📜 Shortcut summary

| Mac combo | Linux action | Effect         |
|-----------|--------------|----------------|
| ⌘ + C     | Ctrl + C     | Copy           |
| ⌘ + V     | Ctrl + V     | Paste          |
| ⌘ + X     | Ctrl + X     | Cut            |
| ⌘ + Z     | Ctrl + Z     | Undo           |
| ⌘ + A     | Ctrl + A     | Select all     |
| Ctrl + C  | Ctrl + C     | Terminal SIGINT |

---

## 9. 🧾 Result

You now have:
- A **fully functional macOS-style editing experience** on Ubuntu 24.04
- A **persistent systemd user service** for `xremap`
- **No global key swaps**, so terminal shortcuts still work
- Compatibility with **Wayland** (GNOME, Ubuntu default)

---

## 10. 💡 Notes

- The correct location for user services is:

```
~/.local/share/systemd/user/xremap.service
```

- Don't use `~` inside systemd `ExecStart`; use `%h` or full paths.
- Your user **must** belong to the `input` group and `uinput` must be loaded.

---

## 11. 🧰 Troubleshooting

Check logs if the service fails:

```bash
journalctl --user -u xremap.service -n 50 --no-pager
```

To stop and disable the service:

```bash
systemctl --user disable --now xremap.service
```

To remove everything:

```bash
rm ~/.local/share/systemd/user/xremap.service
rm -rf ~/.config/xremap
systemctl --user daemon-reload
```

To verify which key is being captured (Alt_L, etc.), run:

```bash
RUST_LOG=debug xremap ~/.config/xremap/config.yml
```

---

## 12. 🏁 Summary

macOS-style shortcuts on Ubuntu 24.04 (Wayland):

- ✅ `⌘ + C`, `⌘ + V`, `⌘ + X`, etc. behave like macOS
- ✅ No disruption to terminal behavior
- ✅ Works across all Wayland-native GUI apps
- ✅ Automatically starts with your session
