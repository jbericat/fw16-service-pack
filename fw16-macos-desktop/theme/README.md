# WhiteSur-Dark theme and icons

The **WhiteSur theme and icons** feature installs the pinned [WhiteSur GTK theme](https://github.com/vinceliuice/WhiteSur-gtk-theme) and [WhiteSur icon theme](https://github.com/vinceliuice/WhiteSur-icon-theme) that match the current GNOME 50 desktop baseline. The theme uses dark windows at normal opacity with the default blue accent, plus the full icon set. The cursor remains on `Yaru` at 24 px.

## Pinned sources

| Component | Upstream commit | Build options |
| --- | --- | --- |
| GTK and GNOME Shell theme | `99247ecd219bdc1c7409baff062b4aafcf1102a7` | `-c dark -o normal` |
| Icon theme | `73d8040da51a9ed74e47c7366e7e9ff437601a5c` | default install (`WhiteSur`, `WhiteSur-dark`, `WhiteSur-light`) |

Source archives come from fixed HTTPS URLs and are verified with SHA-256 before unpacking. `sassc`, `glib-compile-resources`, `xmllint` and `gtk-update-icon-cache` build and index the themes. The installer also requires the `gnome-shell-extension-user-theme` package for GNOME's User Themes extension.

## Installed files

- GTK and Shell themes: `~/.themes/WhiteSur-Dark`, `~/.themes/WhiteSur-Dark-hdpi`, `~/.themes/WhiteSur-Dark-xhdpi`.
- Icons: `~/.local/share/icons/WhiteSur`, `~/.local/share/icons/WhiteSur-dark`, `~/.local/share/icons/WhiteSur-light`.
- GTK3: `~/.config/gtk-3.0/gtk.css` receives a managed block that restores the 42 px WhiteSur headerbar height for Mousepad, whose application-priority CSS otherwise shrinks its titlebar. Existing user CSS is preserved inside the same file and restored on uninstall.
- GTK4/libadwaita: `~/.config/gtk-4.0/assets`, `gtk.css`, `gtk-dark.css` and `windows-assets` link to `~/.themes/WhiteSur-Dark/gtk-4.0/`; `~/.config/gtk-4.0/settings.ini` enables the dark preference while keeping other settings.
- GNOME: [the preferences snapshot](preferences.ini) sets `gtk-theme='WhiteSur-Dark'`, `icon-theme='WhiteSur-dark'`, `color-scheme='prefer-dark'`, `accent-color='blue'` and the User Themes Shell theme name `WhiteSur-Dark`. The installer enables `user-theme@gnome-shell-extensions.gcampax.github.com`; log out and back in if the Shell theme or GTK4 apps do not refresh immediately.

Reapply the feature to repair changed theme files or links. The previous files, links, `settings.ini` and theme settings are kept under `~/.local/state/fw16-service-pack/theme-backup-*` and `theme-state.json`. Uninstall the feature alone to remove the WhiteSur themes and restore the saved files and settings (falling back to `Yaru-blue-dark` and an empty Shell theme):

```bash
bash install.sh --uninstall theme --apply
```

Theme and icon tweaks use the pinned [overlay](overlay/) after the upstream WhiteSur build, keeping the upstream source trees unmodified and reproducible:

- `overlay/icons/` replaces the Finder-style Thunar and Files/Nautilus icons with a standard blue folder at `apps/scalable/org.xfce.thunar.svg`, `apps/22/org.xfce.thunar.svg`, `apps/scalable/file-manager.svg` and `apps/22/system-file-manager.svg`, and replaces the 16 px `status/16/image-missing.svg` fallback with a welcome image-preview icon for Thunar's empty sidebar preview placeholder (Thunar 4.20.7 creates it with `gtk_image_new_from_file("")`). It then refreshes the icon cache. Other `image-missing` sizes keep the upstream icon.
- `overlay/gtk-3.0/gtk.css` is appended to the built `WhiteSur-Dark/gtk-3.0/gtk.css` and `gtk-dark.css`. It raises GTK3's fallback titlebar (`headerbar.default-decoration`, used by Thunar) to the regular 42 px WhiteSur headerbar height and padding, removes the horizontal separator lines and shadows between the titlebar, menubar, toolbar and content in Thunar and Mousepad, aligns their horizontal toolbar padding, and gives Mousepad's toolbar the same `#373737` background as its titlebar.
- `overlay/gtk-3.0/user.css` is installed as a marked block in `~/.config/gtk-3.0/gtk.css` to override Mousepad's application-priority `headerbar { min-height: 0px; }` rule. The block preserves other user CSS and is removed or restored on uninstall.

Thunar keeps its default fallback decorations and Mousepad keeps its menubar and toolbar preferences; choosing CSD/pathbar-in-headerbar or hiding those bars is a separate option. Reapply the theme feature to refresh the overlays or remove them with uninstall. The dock feature no longer changes the GTK or icon theme, so reapplying the dock does not reset WhiteSur.
