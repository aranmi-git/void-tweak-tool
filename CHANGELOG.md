# Changelog

## 2026.12.03 — 1.3.0

### Added
- **Remove desktops and window managers** (Desktop page). Each installed desktop gets a Remove button. It removes that
  desktop's own packages (and dependencies nothing else needs) plus its login entries. Programs another installed
  desktop also uses (Waybar, foot, alacritty…) and the shared X11/Wayland/session basics stay. The desktop you are
  logged in to cannot be removed.
- **Login screen entries** (Desktop page). Every session from `/usr/share/xsessions` and `/usr/share/wayland-sessions`
  is listed with where it came from: a package, void-install.sh's "(Void session)" entries, or added by hand.
  - Remove any entry. A backup goes to `/var/lib/void-tweak-tool/sessions-removed`, and "Removed entries" restores it.
  - Entries a package installed stay hidden after updates (an xbps `noextract` rule).
  - Entries whose program is not installed are flagged, and "Remove broken entries" clears them in one go.
- **Rice compatibility check** before installing a rice. It reads the configs' autostart lines and:
  - installs the programs they start (Waybar, mako, swaybg, polkit agents…), not only the ones with a config folder;
  - switches Sway to **SwayFX** when the rice uses blur, shadows or rounded corners (plain Sway refuses those lines
    and stops at a blank screen);
  - rewrites Arch-only paths (`/usr/lib/polkit-gnome/…`, `@sysconfdir@`), turns off `systemctl` lines and
    `--systemd` flags;
  - points missing wallpapers at your wallpaper from the Wallpapers page;
  - copies scripts the config runs from outside `~/.config` (for example `~/bin/…`);
  - shows a verdict ("Should work on Void", or what is still missing) before you confirm.

### Fixed
- Repositories with theme variants (szorfein's swayfx-themes) no longer mix a theme folder over the real config.
- Fixes are never written through a symbolic link that leads outside your home folder.

## 2026.12.02 — 1.2.2

### Fixed
- **Links still did not open.** The tool runs as root and had to rebuild your session (D-Bus, Wayland, X authority)
  to start a browser, so the request could be lost (typically Firefox on Wayland, or without a shared D-Bus).
  The launcher now runs a small link opener *in your own session* before asking for your password. The tool hands it
  web addresses through a private pipe (mode 600), and it opens them with xdg-open, `gio open` or your browser,
  exactly as if you had clicked a link. Only http(s) addresses are accepted. Opener log: `~/.cache/void-tweak-tool/open.log`.
- When the tool is started another way (sudo, a root shell), it still falls back to starting the browser itself, and
  failures are now written to the session log with the browser's error message.

## 2026.12.02 — 1.2.1

### Fixed
- **"Open on GitHub" did nothing**: Void does not install xdg-utils, and failures were silent. Links now try xdg-open,
  `gio open` and any installed browser (as you, never as root), and show the link with a Copy button if nothing works.
  xdg-utils is now a dependency.
- **Sluggish window**:
  - GTK uses the hardware renderer again (it was forced to slow software rendering on Wayland; `VTT_RENDERER=cairo` brings that back if needed).
  - Pages re-read the system only after a task ran (or after a minute), not on every click.
  - The package list is re-read only when xbps's database changes.
  - All service states come from one `sv` call, in the background.
  - Network details and wallpaper previews load in the background.
  - Task output is drawn in batches instead of line by line.
- Commands run as you now find `runuser` even when `/usr/sbin` is not in PATH.

## 2026.12.02 — 1.2.0

### New
- **Rices page:** the 5 most-starred rices (updated within the past year) for each desktop and window manager in VTT, 79 in all.
  Install = download → read layout → install the Void packages its configs need → back up → copy. Restore puts your files back.
- Theme packs (GTK, icons, cursors, Plasma global themes, colour schemes, window decorations) install into `~/.local/share`.
- dconf-based desktops (GNOME, Cinnamon): rice settings are loaded after your current settings are dumped; restore resets and reloads them.
- Serpantinum and iNiR run their own Void-capable installers in a terminal, as you.
- Wallpapers that ship with a rice land in `~/Pictures/Wallpapers/<rice>` and appear on the Wallpapers page.

### Technical Details
- `tools/rices-harvest/` holds the scripts that build the list. Every pick's install plan was checked against its real repository listing.

## 2026.12.02 — 1.1.0

### New
- **Wallpapers page:** browser with thumbnails, one-click setter for every Void desktop and window manager, LightDM login background, downloadable packs, xbps wallpaper packages and tools.
- 11 original wallpapers (CC0), plus the bundled sheepla and lisp-alien CC0 sets.
- **Dotfiles page:** starter configs for 16 programs, colour themes (16 schemes × up to 8 apps), bash/fish extras, Starship and fastfetch presets, Neovim starters, Oh my tmux!.
- **GRUB boot themes** on the Appearance page.
- `CREDITS.md` lists every third-party source and its license.

### Technical Details
- The launcher passes the session D-Bus address, so the wallpaper and presets run as your user, not as root.
- Downloads use sparse git clones (only the listed folders). All 91 theme URLs were checked when this release was made.

## 2026.12.02 — 1.0.0

### Installation
- `install.sh`: one-line install with curl or wget, or from a git clone; `--uninstall`, `--branch`, `--no-deps`, `--no-services`.
- README install section covers curl, wget, git, make and xbps-src.

### What Changed
- First release: ArchLinux Tweak Tool remade for Void Linux as a new GTK4/Python code base.
- 17 pages: Status, Appearance, Desktop, Display manager, Drivers, Kernels, Locale & time, Logging,
  Maintenance, Network, Packages, Performance, Repositories, Services, Shells, Software, Users & groups.
- Changes run in an in-app task window (confirm → live output → result) instead of a pop-up terminal.

### Technical Details
- xbps for packages, runit for services, dracut through `xbps-reconfigure`, socklog for logs.
- Display manager switches go through a one-shot `/etc/rc.local` action, so the running session is never killed.
- Mirror list taken from void-linux/xmirror (`mirrors.yaml`, enabled mirrors).
- Unit tests with a fake root (`VTT_ROOT`), plus a `bash -n` check of every generated script.
