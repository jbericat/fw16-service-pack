# macOS-style keyboard map research

The Framework Laptop 16 ANSI keyboard has four keys to the left of Space. The current hardware keymap swaps **Fn and Ctrl** to match Mac muscle memory. The two physical keys have swapped **Dymo labels** so the legends match what the keys do.

## Approved keyboards

| Keyboard | Layout | Use |
| --- | --- | --- |
| Framework Laptop 16 built-in keyboard | US ANSI | Linux laptop reference and hardware Fn/Ctrl swap |
| Mac built-in keyboard | US ANSI | macOS reference for physical layout and shortcuts |
| Logitech MX Keys Mini | US ANSI | Approved external keyboard for both platforms. Two units, including a spare |

These are the keyboards used to verify layout and shortcut consistency between macOS and Linux. The shared US ANSI layout is the baseline. Verify modifier behavior on each keyboard when testing a shortcut.

## Installed modules

| Module | USB ID | Reported firmware |
| --- | --- | --- |
| Framework Laptop 16 ANSI keyboard | `32ac:0012` | 0.31 |
| Framework Laptop 16 numpad | `32ac:0014` | 0.31 |

The Fn/Ctrl swap is part of the keyboard's device-side mapping. Linux shortcut remapping is a separate layer. The Linux goal is for the key used as Command to trigger copy and paste in desktop apps and terminals, with Ctrl+C still available to interrupt terminal commands.

## Back up and verify the live layout

1. Open the [Framework keyboard configurator](https://keyboard.frame.work/) and grant access to the ANSI keyboard.
2. Use **Save Current Layouts** to export the current keyboard layout. Repeat for the numpad.
3. Compare the exports with the [recovered backups](layout-backups/). The JSON device name and vendor/product ID take precedence over the filename.
4. Verify the Fn/Ctrl swap on the laptop before designating a snapshot as the current layout.

The backup folder contains eight historical VIA JSON snapshots. The current live layouts still need exporting and comparing. Save the layout as JSON for keymap recovery. A firmware image is only needed if the module itself needs reflashing.

## Linux shortcut history

The two keyd configurations were recovered from this laptop. The [Wayland xremap notes](xremap-wayland-notes.md) came from the legacy workstation project. The running xremap service uses `~/.config/xremap/config.yml`. It maps Left Alt+C/V to Ctrl+C/V in ordinary apps and routes Copy to Ctrl+Insert and Paste to Shift+Insert in VS Code. Ghostty has explicit clipboard bindings.

## Shortcut inventory

**Left Alt** means the physical key used as Command on the Framework. **Super** means the Linux Super modifier. Working shortcuts reported by the user, settings observed on disk, and proposed changes are marked separately.

### Hardware and shared remapper

| Action | Key or mapping | File or setting | Status and change |
| --- | --- | --- | --- |
| Match the Mac's Fn/Ctrl positions | Fn ↔ Ctrl | Keyboard module's VIA layout | Hardware swap and Dymo labels documented. Export the live ANSI layout. |
| Copy and paste in ordinary GUI apps | Left Alt+C / Left Alt+V → Ctrl+C / Ctrl+V | `~/.config/xremap/config.yml`, loaded by `~/.local/share/systemd/user/xremap.service` | Configured outside VS Code. Paste works in GNOME apps per user report. |
| Route clipboard chords by app | Left Alt+C / Left Alt+V | `~/.config/xremap/config.yml` | VS Code receives Ctrl+Insert / Shift+Insert. Ghostty receives the original Alt chords once its clipboard bindings are installed. Other remaps stay in their own block. |
| Keep terminal interrupt | Ctrl+C | Shared remapper and terminal keybindings | Acceptance check. Leave the Ctrl+C chord available to the terminal. |

### GNOME desktop and apps

| Action | Key | File or setting | Status and change |
| --- | --- | --- | --- |
| Clipboard in GNOME apps | Left Alt+C / Left Alt+V | Shared xremap clipboard rules above | Keep existing behavior. Verify copy in the same apps where paste works. |
| Open Spotlight-style search | Alt+Space | ArcMenu `runner-hotkey` and GNOME `activate-window-menu` in [desktop snapshot](../../fw16-macos-desktop/gnome-desktop.ini) | Configured. The GNOME window-menu chord is cleared. |
| Open overview | Shift+Super+A | GNOME Shell `toggle-overview` in desktop snapshot | Configured. |
| Switch workspace left or right | Ctrl+Super+Left / Right | GNOME WM `switch-to-workspace-left/right` in desktop snapshot | Configured. The [OpenLogi profile](../../workstation-toolset/openlogi/profile.json) sends these chords from mouse gestures. |
| Open terminal | Ctrl+Super+T | GNOME media keys `terminal` in desktop snapshot | Configured. |
| Lock screen | Ctrl+Alt+Q | GNOME media keys `screensaver` in desktop snapshot | Configured. |
| Open Settings | Menu key | GNOME media keys `control-center` in desktop snapshot | Configured. |
| Screenshot / clipboard history | Ctrl+Super+X / Ctrl+Super+V | GNOME custom media keys. See [desktop restore notes](../../fw16-macos-desktop/README.md) | Configured for Flameshot and CopyQ. Restore manually. |

The workspace chord is Ctrl+Option+Left/Right on macOS and Ctrl+Super+Left/Right on the Framework. Both are user-confirmed. GNOME Mutter's half-tiling shortcuts were already empty. Ubuntu Tiling Assistant still bound Super+Left/Right, so those two entries were removed and the separate keypad tiling bindings were retained. The GNOME Ansible snapshot persists the change. On macOS, the goal is to free Fn+Ctrl+Left/Right. The local Mac change still needs to be done and verified.

### Ghostty

Cmd+T opens a new tab in iTerm2. On the Framework, the shared xremap rule translates Left Alt+T to Ctrl+T, and the user confirmed that Ghostty's Bash session opens Atuin. The user is retiring Atuin. The target is to let Left Alt+T reach Ghostty and bind it to a new terminal tab while preserving the existing browser new-tab mapping.

In iTerm2, the user navigates panes with Option+Command+Arrow in all four directions. Ghostty uses Super+Alt+Arrow in all four directions. GNOME moves between the desktop, Activities, and app grid with Ctrl+Super+Up/Down. This frees Super+Alt+Up/Down for Ghostty pane focus.

| Action | Key | File | Status and change |
| --- | --- | --- | --- |
| Copy terminal selection | Left Alt+C | `~/.config/ghostty/config.ghostty` | Applied by Ansible. |
| Paste clipboard | Left Alt+V | Same file | Applied by Ansible. |
| Interrupt foreground command | Ctrl+C | Same file | Preserve terminal behavior. Test by interrupting a foreground `sleep`. |

### VS Code

Use **Preferences: Open Keyboard Shortcuts (JSON)** in the active VS Code profile. The default profile file is `~/.config/Code/User/keybindings.json`. Merge the following entries with the existing bindings.

| Action | Key | Command | When | Status |
| --- | --- | --- | --- | --- |
| Copy in editor | Left Alt+C | `editor.action.clipboardCopyAction` | `editorTextFocus && !terminalFocus` | Applied locally |
| Paste in editor | Left Alt+V | `editor.action.clipboardPasteAction` | `editorTextFocus && !terminalFocus` | Applied locally |
| Copy terminal selection | Left Alt+C | `workbench.action.terminal.copySelection` | `terminalFocus && terminalTextSelected` | Applied locally |
| Paste into terminal | Left Alt+V | `workbench.action.terminal.paste` | `terminalFocus` | Applied locally |
| Split focused terminal | Super+Alt+E | `workbench.action.terminal.split` | `terminalFocus` | Managed by Ansible |
| Maximize or restore panel | Alt+M | `workbench.action.toggleMaximizedPanel` | Default and Personal profiles | Existing Default binding preserved, Personal managed by Ansible |

VS Code receives Ctrl+Insert and Shift+Insert from xremap. The editor and terminal have their own focus-scoped bindings. Other contexts, including the chat webview, receive the native clipboard keys. Verify Copy and Paste in all three contexts. Ctrl+C remains the terminal interrupt.

### Existing Command-position shortcuts

These rules live in the [original xremap snapshot](config/xremap-original.yml) and the [Ansible-managed template](config/xremap.yml.j2). The terminal rollout changed the clipboard routing and added terminal bindings. The other Command-position remaps below were carried forward.

| Action or intent | Framework chord | Existing mapping | Evidence |
| --- | --- | --- | --- |
| Undo / redo | Left Alt+Z / Left Alt+Shift+Z | Base Z rule is Left Alt+Z → Ctrl+Z | Both chords work in the user's tested context. Record the app and redo event when identified. |
| Cut / select all | Left Alt+X / A | Ctrl+X / A | Rule present |
| Find / save | Left Alt+F / S | Ctrl+F / S | Rule present |
| Bold / italic | Left Alt+B / I | Ctrl+B / I | Rule present. Action depends on app and focus. |
| New tab or other app action | Left Alt+T | Ctrl+T | Rule present. Action depends on app and focus. |
| App-specific Ctrl+K | Left Alt+K | Ctrl+K | Rule present. Keep separate from the physical Ctrl+K terminal test. |

### Browsers and web editors

Record these contexts separately before changing GUI bindings. Compare the same physical chords on macOS and the Framework, then mark the working behavior to preserve.

| App | Contexts to test | Actions to capture | Configuration to check |
| --- | --- | --- | --- |
| Firefox | Browser chrome, address bar, and an editable page field | Tabs, location/search, clipboard, undo/redo, and text navigation | Browser settings, GNOME, and shared xremap rules |
| Chrome | Browser chrome, address bar, and an editable page field | Same checks as Firefox, with results recorded independently | Browser settings, GNOME, and shared xremap rules |
| Google Docs | Document canvas in Firefox or Chrome | Clipboard, undo/redo, word and line movement, selection, and deletion | Google Docs shortcuts, browser focus, and shared xremap rules |
| Microsoft 365 | Word for the web editor and Excel for the web grid or cell editor | Clipboard, undo/redo, text or cell movement, and selection | Microsoft 365 app shortcuts, browser focus, and shared xremap rules |

### Browser defaults and Thunar tab navigation

Thunar and Nautilus use Ctrl+Click for noncontiguous selection. The shared xremap file-manager block maps Left Alt+Click to Ctrl+Click and Left Alt+Shift+N to Ctrl+Shift+N while those apps are focused, matching Finder's Cmd+Click and Cmd+Shift+N. xremap runs with `--mouse` so it also reads mouse buttons.

Finder’s **Show Previous Tab** and **Show Next Tab** App Shortcuts worked with Cmd+Left/Right. Thunar keeps the matching Left Alt+Left/Right rule. Chrome and Firefox use their own tab-navigation defaults on both platforms. This preserves their text and page-history shortcuts.

For web editing, xremap translates Left Alt+U to Ctrl+U in Firefox and Chrome. The remap is browser-scoped. The focused page decides whether Ctrl+U underlines.

### Forward Delete on the Framework ANSI keyboard

Fn activates VIA Layer 1. Backspace is at matrix row 5, column 14. Layer 1 was transparent at that position. Set it to `KC_DEL` (0x004c) while keeping Layer 0 at `KC_BSPC` (0x002a). Readback confirmed the change on the ANSI module (USB 32ac:0012). The key now sends Forward Delete to Linux at the hardware level. To restore the old behavior in VIA, set Layer 1 Backspace back to Transparent. A new layout export can capture the complete current keyboard mapping.

### Other apps and recovered notes

- **Nautilus, GNOME Terminal, Console, and Ptyxis** appear in the older `~/.config/gnome-macos-remap/config.yml`. It includes app-specific navigation, terminal clipboard actions, and interrupt behavior. The running xremap service points to a different file.
- The [Wayland remapping notes](xremap-wayland-notes.md) from `devops-lab` already describe the shortcut-only copy/paste experiment.
- The Framework optimization status notes also record a historical Terminator pane-split conflict involving Super+Alt+E/O. Track any extra iTerm2 bindings separately when measured.

## Apply the configuration with Ansible

[The workstation playbook](../../ansible/workstation.yml) uses `gnome`, `ghostty`, `vscode`, and `xremap` tags. The `vscode` tag applies VS Code bindings and updates xremap together. The `clipboard` tag applies both apps before switching xremap. Untagged runs apply the existing GNOME setup. Clipboard changes are opt-in.

```bash
ansible-playbook ansible/workstation.yml --tags vscode --check
ansible-playbook ansible/workstation.yml --tags vscode
```

Run as the logged-in desktop user. The VS Code tasks expect a VS Code user settings directory and the GNOME-compatible xremap binary at `~/.local/bin/xremap`. The `xremap` tag installs the [systemd user unit](config/xremap.service) in `~/.config/systemd/user/`, enables it at login, and starts it. Ansible reloads systemd when the unit changes and restarts the service when the unit or its watched config changes. The playbook targets the Default profile and any profile named Personal, which it discovers by name in VS Code metadata. For another profile or installation, use **Preferences: Open Keyboard Shortcuts (JSON)** in that profile to identify its file and pass `-e "vscode_keybindings=/path/to/profile/keybindings.json"` to apply only to that file. The app tasks merge marked blocks and the xremap task backs up the replaced file. When applying the Ghostty tag or the combined clipboard tag, ensure the Ghostty config exists and reload Ghostty afterward.

The [original xremap config](config/xremap-original.yml) records the current working baseline. The [scoped config template](config/xremap.yml.j2) preserves the other Alt shortcuts and routes Alt+C to Ctrl+Insert and Alt+V to Shift+Insert in VS Code. It also excludes Ghostty when Ghostty has the matching clipboard bindings and swaps Left Alt and Left Super only for Mac-layout Logitech keyboards (such as MX Keys Mini for Mac through a Bolt receiver), whose Command key otherwise sends Super and steals Command-position chords. The exclusions use the installed desktop application IDs and window classes as starting values. Confirm the matches in your GNOME session when testing. The VS Code rollout passed Ansible syntax checks and a second run reported zero changes. Physical-key testing in the editor and terminal is a separate acceptance check.

## Observed shortcuts on macOS

These observations are the source of truth for reproducing the user's Mac behavior on Linux. Record the app, profile, and focused UI once identified. This first set applies to the context tested. Use separate rows or tables if another app behaves differently.

| Mac chord | Observed behavior |
| --- | --- |
| Command+Left / Right | Switch to the tab on the left / right |
| Command+Up / Down | No observed action |
| Command+Delete | No observed action |
| Fn+Left / Right | Moves to the line boundary. Confirm the destination for each direction separately |
| Fn+Up / Down | No observed action |
| Fn+Delete | Forward Delete (Supr) |

### VS Code integrated terminal on macOS

The user observes this deletion behavior in VS Code's integrated terminal and has grown accustomed to it. iTerm2 behaves differently with the same chords. Treat the observed VS Code behavior as the reference for that app and record iTerm2 separately when measured.

| Mac chord | Observed behavior | VS Code shortcut trace |
| --- | --- | --- |
| Option+Backspace | Deletes backward to a space in the observed example | Matched `workbench.action.terminal.sendSequence` |
| Control+Backspace | Stops at punctuation or whitespace in the observed examples | No matching `when` clause |
| Option+Left / Right | Move backward / forward by whitespace-delimited chunks | Not captured |
| Control+Left / Right | Move backward / forward by smaller units, stopping at punctuation or whitespace | Not captured |

Record the active shell and the Option binding's `args.text` before reproducing this on Linux. For Control+Backspace, the trace confirms that no VS Code keybinding matched in that context. The terminal input and shell editing binding still need verification.

## Bash history completion and Readline

Type the start of a command, then search previous commands with that prefix. Repeating the shortcut moves through matching history. Bash Readline calls this `history-search-backward`. Ctrl+R is a separate incremental search.

| Action | Mac chord reported | Framework 16 chord | Framework configuration |
| --- | --- | --- | --- |
| Find an older command matching the typed prefix | Ctrl+Up | Fn+Up sends Page Up | `/etc/inputrc` maps `\e[5~` to `history-search-backward` |
| Move forward through matching commands | To verify | Page Down, expected from Fn+Down | `/etc/inputrc` maps `\e[6~` to `history-search-forward` |

Treat `/etc/inputrc` as part of the keyboard configuration inventory. The current file also binds word movement, delete-word, and line start/end sequences. Capture the intended Readline bindings before changing terminal navigation. No per-user `~/.inputrc` or `INPUTRC` override was found. To reproduce the prefix search without replacing unrelated system defaults, manage the relevant bindings and verify the terminal sends the expected sequences.

## Framework terminal navigation

The observed Mac behavior is the reference. On the Framework, Left Alt is the Command-position key and Super is the Option-position key for these terminal shortcuts.

| Action | Mac chord | Framework chord | Configuration |
| --- | --- | --- | --- |
| Move by whitespace-delimited chunks | Option+Left / Right | Super+Left / Right | Terminal sequence and Bash Readline big-word bindings |
| Move by punctuation-aware words | Control+Left / Right | Ctrl+Left / Right | Readline backward/forward word |
| Delete a whitespace-delimited chunk backward | Option+Backspace | Super+Backspace | Sends Ctrl+W |
| Delete a punctuation-aware word backward | Control+Backspace | Ctrl+Backspace | Sends Escape then DEL |
| Delete to the end of the command line | Control+K | Ctrl+K | Sends the Bash Readline kill-line chord |
| Start / end of command line | Fn+Left / Right | Fn+Left / Right (Home / End) | Sends Ctrl+A / Ctrl+E |
| Search backward / forward by typed command prefix | Ctrl+Up for backward | Ctrl+Up / Down, or Fn+Up / Down | Page Up / Down sequences |
| Previous / next terminal tab | Command+Left / Right | Left Alt+Left / Right | Ghostty tab or VS Code terminal focus |
| Split right / down in Ghostty | Option+Command+E / O | Super+Alt+E / O | Right for E and down for O pending confirmation of the intended directions |

Run `ansible-playbook ansible/workstation.yml --tags terminal` to configure Readline, Ghostty, both VS Code profiles, and xremap. The `readline` tag manages the Bash bindings in `~/.inputrc`. On this laptop, the file includes `/etc/inputrc` so the system settings remain in effect. The VS Code navigation bindings apply to detected Bash sessions. Open a new Bash session and reload Ghostty's configuration after applying.

The Bash word-motion, deletion, and Ctrl+K behaviors passed an interactive shell test with synthetic text. Check the physical chords in both apps, the two Ghostty split directions, and clipboard behavior in the VS Code editor, integrated terminal, and chat composer.

## Touchpad and mouse gesture observations

GNOME documents three-finger swipe up for Activities and three-finger left/right for workspace switching. Its stock gesture list has no per-app Exposé sequence. Super+Tab opens the grouped application switcher, where Left/Right moves between apps. Super+the key above Tab switches through windows within an app. [GNOME gestures](https://help.gnome.org/gnome-help/touchscreen-gestures.html) · [GNOME window switching](https://help.gnome.org/gnome-help/shell-windows-switching.html)

The Mac reference is a three-finger swipe down for App Exposé followed by left/right swipes. The live Linux MX Master 3S mappings are captured in the [OpenLogi profile](../../workstation-toolset/openlogi/profile.json). Its workspace gesture directions are intentionally recorded as they are configured. The Mac Logi Options+ profile still needs checking for exact directions. [Apple Multi-Touch gestures](https://support.apple.com/en-la/102482)

## Future idea — Keyboard layout interoperability

Explore whether a common physical keyboard standard could make it easier to switch between laptops from different manufacturers and across operating systems. Start with the placement of Fn and Ctrl, the number and order of modifier keys left of Space, and whether users can remap and relabel those keys. Keep regional character layouts such as ANSI and ISO in scope as distinct compatibility cases.

Consider voluntary standards and whether an EU interoperability requirement could help. Use the Framework 16 and Mac comparison to document where physical differences disrupt muscle memory and what a minimum compatibility standard would need to specify.
