# Void Linux Tweak Tool (VTT)

A graphical tool to configure and maintain **Void Linux**: xbps, repositories and mirrors, runit services, kernels, drivers, desktops, display managers, locale, network, performance, logging, shells, software, appearance and users.

It is a Void Linux remake of [ArchLinux Tweak Tool](https://github.com/kirodubes/archlinux-tweak-tool) by Erik Dubois, Brad Heffernan and Cameron Percival. It keeps ATT's ideas: GTK4 + Python, a sidebar of pages, a `feature.py` + `feature_gui.py` split, and the rule that the tool never works as a black box. Every command was rewritten for Void. **This is not an official Void Linux project.**

## Install

Requires Void Linux (glibc or musl) and a graphical session. Each method below installs the dependencies (`python3 python3-gobject gtk4 polkit pciutils xdg-utils make`), copies the tool to `/usr`, and enables `dbus` and `polkitd` if they are off.

### One line with curl

```sh
curl -fsSL https://raw.githubusercontent.com/aranmi-git/void-tweak-tool/main/install.sh | sudo sh
```

Using doas instead of sudo:

```sh
curl -fsSL https://raw.githubusercontent.com/aranmi-git/void-tweak-tool/main/install.sh | doas sh
```

Want to read the script first? Download it, look, then run it:

```sh
curl -fsSLO https://raw.githubusercontent.com/aranmi-git/void-tweak-tool/main/install.sh
less install.sh
sudo sh install.sh
```

No curl yet? `sudo xbps-install -S curl`, or use wget:

```sh
wget -qO- https://raw.githubusercontent.com/aranmi-git/void-tweak-tool/main/install.sh | sudo sh
```

### With git

```sh
sudo xbps-install -S git
git clone https://github.com/aranmi-git/void-tweak-tool.git
cd void-tweak-tool
sudo ./install.sh
```

To update later:

```sh
cd void-tweak-tool && git pull && sudo ./install.sh
```

### Manual (make)

```sh
sudo xbps-install -S python3 python3-gobject gtk4 polkit pciutils xdg-utils make
git clone https://github.com/aranmi-git/void-tweak-tool.git && cd void-tweak-tool
sudo make install
sudo ln -s /etc/sv/polkitd /var/service/    # if polkitd is not enabled yet
```

### As a Void package (xbps-src)

```sh
git clone --depth 1 https://github.com/void-linux/void-packages.git && cd void-packages
./xbps-src binary-bootstrap
mkdir -p srcpkgs/void-tweak-tool
curl -fsSL https://raw.githubusercontent.com/aranmi-git/void-tweak-tool/main/srcpkgs/void-tweak-tool/template \
     -o srcpkgs/void-tweak-tool/template
./xbps-src pkg void-tweak-tool
sudo xbps-install --repository=hostdir/binpkgs void-tweak-tool
```

The template builds a pinned commit, and its checksum is already filled in.

### Installer options

```sh
sudo ./install.sh --branch dev      # another branch (or a tag like v1.0.0)
sudo ./install.sh --no-deps         # skip installing dependencies
sudo ./install.sh --no-services     # don't enable dbus / polkitd
sudo ./install.sh --uninstall       # remove it again
```

Uninstall without a clone:

```sh
curl -fsSL https://raw.githubusercontent.com/aranmi-git/void-tweak-tool/main/install.sh | sudo sh -s -- --uninstall
```

### Start it

Open **Void Linux Tweak Tool** from the menu, or run `void-tweak-tool` (short form: `vtt`). Polkit asks for your password.

Your session needs a polkit agent. Full desktops (Xfce, Plasma, GNOME, MATE…) start one themselves. On a window manager or Wayland compositor, install one and autostart it:

```sh
sudo xbps-install -S polkit-gnome   # then autostart /usr/libexec/polkit-gnome-authentication-agent-1
```

Useful options: `void-tweak-tool --page services` opens one page directly, and `--debug` prints every command.

## Screenshots

| | |
|---|---|
| ![Status](docs/screenshots/status.png) | ![Services](docs/screenshots/services.png) |
| ![Repositories](docs/screenshots/repos.png) | ![Kernels](docs/screenshots/kernels.png) |
| ![Display manager](docs/screenshots/dm.png) | ![Task window](docs/screenshots/task-window.png) |
| ![Wallpapers](docs/screenshots/wallpapers.png) | ![Dotfiles](docs/screenshots/dotfiles.png) |
| ![Rices](docs/screenshots/rices.png) | |

## Pages

| Page | What it does on Void |
|---|---|
| **Status** | Release, libc (glibc/musl), arch, kernel, mirror, repos, package and service counts. Health checks (half-installed packages, polkitd/dbus off, queued boot changes). Update / check updates (`xbps-install -Mnu`, needs no root) / `xcheckrestart`. |
| **Appearance** | GTK themes, icons, cursors, fonts and theme tools from the repos. Writes `gtk-3.0`/`gtk-4.0` `settings.ini` for your user. Turns fontconfig presets on or off (no-bitmaps, sub-pixel, LCD filter, hinting), then runs `xbps-reconfigure -f fontconfig`. **GRUB boot themes:** Catppuccin ×4, Dracula, Rosé Pine and 7 Void themes. Each is installed to `/boot/grub/themes`, then `GRUB_THEME` is set and `update-grub` runs. |
| **Dotfiles** | **Starter configs:** copies the default config Void's packages ship (i3, Sway, bspwm+sxhkd, river, niri, awesome, Openbox, labwc, herbstluftwm, Qtile, Waybar, polybar, dunst, picom, foot, kitty) into `~/.config`, optionally adding a line that loads your wallpaper. **Colour themes:** Catppuccin (4 flavours), Dracula, Rosé Pine (3), Tokyo Night (4), Nord, Gruvbox, Gruvbox Material and Everforest for Alacritty, kitty, foot, btop, rofi, dunst, zathura and Xfce Terminal. Files come from each scheme's official repo, and your config gets a single line that loads them. **Shell:** bash/fish extras with xbps and runit shortcuts, Starship presets, fastfetch presets with preview, kickstart.nvim or LazyVim, Oh my tmux!. |
| **Desktop** | 20 desktops: Xfce, Plasma, GNOME, MATE, Cinnamon, LXQt, LXDE, Budgie, Enlightenment, i3, bspwm, Openbox, awesome, Qtile, herbstluftwm, Sway, niri, river, labwc, Wayfire. Session basics (dbus, elogind, polkit) are installed and enabled with each. **Remove** a desktop: its own packages and login entries go; programs other installed desktops use stay. **Login screen entries:** every X11/Wayland session with where it came from (package, void-install.sh, by hand). Remove any of them, with a backup and Restore. Package entries stay hidden after updates through an xbps `noextract` rule. Entries whose program is missing are flagged. |
| **Display manager** | LightDM, SDDM, GDM, LXDM, greetd+tuigreet, emptty. Switching is runit-safe (see below). Autologin for SDDM, LightDM and GDM. |
| **Drivers** | Detects GPUs from `/sys`. Intel / AMD / nouveau / NVIDIA (current, 470, 390), 32-bit Mesa/NVIDIA libraries, linux-firmware, Intel/AMD microcode (rebuilds the initramfs). Enables nonfree/multilib first when a package needs it. |
| **Kernels** | Installed `linuxX.Y` series and which one the meta package tracks. Install or remove a series (headers too when DKMS is used). Switch between `linux` / `linux-lts` / `linux-mainline` (handles `ignorepkg=linux`). `vkpurge`, initramfs rebuild, GRUB kernel command line. |
| **Locale & time** | Generate glibc locales (`/etc/default/libc-locales` then `xbps-reconfigure -f glibc-locales`), LANG, console KEYMAP (`rc.conf`), X11 layout, timezone (`/etc/localtime`), HARDWARECLOCK, hostname. Aware of musl. |
| **Logging** | Sets up socklog-void (`socklog-unix`, `nanoklogd`, socklog group). Viewer for socklog, dmesg and the VTT session log. `svlogtail` in a terminal. |
| **Maintenance** | Update, sync, clean cache (`-O`), orphans (`-o`), vkpurge, `xbps-pkgdb -a`, `xbps-reconfigure -a`/`-fa`, force reinstall, reset repository keys, alternatives, VTT backup cleanup. |
| **Network** | One manager at a time: NetworkManager, dhcpcd+wpa_supplicant, iwd (with built-in DHCP), ConnMan. The others are disabled. ufw firewall on/off. DNS and interfaces. |
| **Packages** | Repo search with multi-select install/remove. Export and import your manually installed list (`xbps-query -m`). Hold/release (`xbps-pkgdb -m hold`). |
| **Performance** | zram through zramen (size and algorithm in `/etc/sv/zramen/conf`), earlyoom, swappiness (`/etc/sysctl.d`), tlp *or* power-profiles-daemon, thermald, weekly fstrim through cronie. |
| **Repositories** | Toggles for nonfree, multilib, multilib-nonfree and debug. Mirror picker from xmirror's list, with a speed test. Applied the documented way (copy to `/etc/xbps.d`, rewrite the URL, sync). ignorepkg editor. |
| **Rices** | The 5 most-starred GitHub rices per desktop and window manager, updated within the past year: 79 in all. **Install** downloads the rice, reads its layout (a `$HOME` mirror, stow packages, a plain config folder or a theme pack), installs the Void packages for the configs it finds, then copies everything into your home. A **compatibility check** runs first: it installs the programs the autostart lines start, switches Sway to SwayFX for rices that use blur or rounded corners, rewrites Arch-only paths, turns off systemctl lines, replaces missing wallpapers and copies the scripts the config calls. Existing files are moved aside first, and **Restore my files** puts them back. Rices that keep desktop settings in dconf (GNOME, Cinnamon) get those loaded after your current settings are saved. Serpantinum and iNiR run their own installers, which support Void, in a terminal. The rice's own Arch install scripts are never run. |
| **Services** | Quick setups: session basics, PipeWire (exactly as the Void handbook describes), Bluetooth, CUPS, chrony, cronie, sshd, Avahi. Full `/etc/sv` list with enable switch and start/stop/restart. Asks before stopping critical services. |
| **Shells** | Change login shell (`chsh`). Zsh with plugins, fish, bash-completion, starship. Optional starter `~/.zshrc` with xbps aliases. |
| **Software** | Curated apps by category (browsers, office, media, graphics, dev incl. Docker and libvirt with their services and groups, system tools, gaming with Steam/Wine on multilib). Flatpak + Flathub. Restricted packages: sets up `~/void-packages` with `XBPS_ALLOW_RESTRICTED=yes` and builds and installs a package with xbps-src. |
| **Wallpapers** | A browser with thumbnails covering the bundled wallpapers, downloaded packs, `/usr/share/backgrounds`, KDE wallpapers and `~/Pictures`. **Set wallpaper** works on Xfce, Plasma, GNOME/Budgie, Cinnamon, MATE, LXQt, LXDE, Sway, other Wayland compositors (swaybg) and X11 window managers (feh). LightDM login background. Packs to download from their own repos (Void community art, voidwall, Tokyo Night, Rosé Pine, Dracula). Void-packaged wallpapers and wallpaper tools. |
| **Users & groups** | Group checkboxes (wheel, audio, video, input, network, bluetooth, libvirt, docker, socklog, _seatd, …). sudo for wheel (drop-in checked with `visudo -c`) or opendoas. Create a user (the password goes through stdin to `chpasswd`). |

Every package name used was checked against `void-packages/srcpkgs`. The only exceptions are `*-32bit` names, which exist only in the multilib repository.

## Troubleshooting

- **A link does not open.** Start the tool from your desktop with `void-tweak-tool` (not with sudo), so its
  link opener runs in your session. Check `~/.cache/void-tweak-tool/open.log` to see which program was tried,
  and install `xdg-utils` if it says nothing could open the link.
- **A window manager starts to a black screen with only a cursor.** At the login screen, pick the entry ending in
  "(Void session)" (from void-install.sh), or log in to another desktop. Then open Rices → **Restore my files**, and
  install the rice again: version 1.3.0 checks it first and fixes what Void needs. You can remove the extra entries
  on the Desktop page under "Login screen entries".
- **The window stays blank.** Start it with `VTT_RENDERER=cairo void-tweak-tool`.
- **Anything else.** Run `void-tweak-tool --debug` and look at `/var/log/void-tweak-tool/session.log`.

## How it works

- **Confirm → watch → result.** Every change bigger than a toggle goes through `runner.run_task()`. A dialog lists the steps, with an expander showing the exact commands. Then a window streams the live output, and it ends with a success line or the step that failed. Scripts run with `set -eo pipefail`, so nothing runs after a failure. Installs use `xbps-install -y`, so no hidden terminal waits for input.
- **runit-safe display manager switching.** Linking a service into `/var/service` starts it right away, and unlinking a running display manager kills your session. So the new display manager is linked with a temporary `down` file, and it stays down until the next boot. The running one is unlinked from `/etc/rc.local` at the next boot (stage 2 runs that file before `runsvdir`), through a one-shot script in `/etc/void-tweak-tool/boot.d/`.
- **Backups.** Before VTT edits a config file, it saves a copy as `file.vtt-YYYYmmdd-HHMMSS.bak`. Maintenance lists these copies and can delete them.
- **Logs.** Output goes to the console and to `/var/log/void-tweak-tool/session.log`. Run with `--debug` to see every command.
- **Privileges.** `void-tweak-tool` runs as your user and calls `pkexec /usr/libexec/void-tweak-tool/vtt-pkexec`, which has its own polkit action. That helper restores the display and Wayland variables, then starts the app as root. Started without root, the app still opens, but changes are disabled.
- Options: `--page services` opens a page directly, `--debug` prints every command.

## Wallpapers and themes: what's bundled, what's downloaded

The repository bundles only images we may redistribute. Everything else is downloaded on your machine, from its own repository, and the license is shown first. [CREDITS.md](CREDITS.md) lists every source.

| | Source | License |
|---|---|---|
| Bundled | VTT originals (11, built with `tools/make-wallpapers.sh`) | CC0. The Void logo comes from `void-artwork`, which is public domain |
| Bundled | [sheepla/wallpapers](https://github.com/sheepla/wallpapers) | CC0 |
| Bundled | [t-sin/lisp-alien-wallpapers](https://github.com/t-sin/lisp-alien-wallpapers) (rendered images only) | CC0 |
| Download | oSoWoSo/void-artwork, mngshm/voidwall, tokyo-night/wallpapers, rose-pine/wallpapers (minus anime/manga/Minecraft), dracula/wallpaper | See CREDITS.md |
| Download | Colour themes from catppuccin, dracula, rose-pine, folke/tokyonight.nvim, alacritty/alacritty-theme, kovidgoyal/kitty-themes, nordtheme | MIT / Apache-2.0 / GPL-3.0 |
| Download | GRUB themes from catppuccin, dracula, rose-pine, oSoWoSo | MIT / CC-BY-4.0 |
| Download | kickstart.nvim, LazyVim starter, gpakosz/.tmux | MIT / Apache-2.0 / MIT |

## How the rice list was made

The list was built on 2026-12-02. Candidates came from GitHub repository search (topics such as dotfiles, rice, ricing and unixporn, plus per-desktop names) and from code search for each desktop's own config files. A repository stays only if:
- it was updated since 2025-12-02 and has at least 5 stars;
- it really contains a config for that desktop (e.g. `i3/config`, Plasma's panel layout, `lxqt/panel.conf`);
- it isn't a Nix-only setup, software project, distro build tree or Docker image.

The full-desktop candidates were then reviewed by hand. Full desktops have few public rices, so some have fewer than five:

| | Rices |
|---|---|
| i3, bspwm, Openbox, awesome, Qtile, herbstluftwm, Sway, niri, river, labwc, Wayfire, Xfce, Plasma, GNOME | 5 each |
| Cinnamon | 3 |
| LXQt | 2 |
| MATE, LXDE, Budgie, Enlightenment | none found |

Hyprland is not in Void's repositories, so Hyprland-only rices (end-4, caelestia, JaKooLit…) are not listed. `tools/rices-harvest/` rebuilds the list.

## What changed from ATT

Replaced: pacman → xbps, systemd → runit, mkinitcpio → dracut via `xbps-reconfigure`, `/etc/pacman.conf` repos → `void-repo-*` packages plus `/etc/xbps.d`, reflector → xmirror's mirror list, journal → socklog, AUR → xbps-src restricted builds, `localectl`/`timedatectl`/`hostnamectl` → `rc.conf`, `locale.conf`, `/etc/localtime`, `/etc/hostname`.

Left out, because they are Arch- or Kiro-specific: AUR helpers, Chaotic-AUR / nemesis repos, the Kiro themer and Celestial/Arc theme packs, ISO builder, Plymouth, SDDM theming, AI tools page, btrfs snapshot page, hybrid graphics. Wallpapers, dotfiles, fastfetch presets and GRUB themes came back in 1.1.0 as Void pages. They can be added back as Void pages later.

## Development

```sh
make test     # unit tests: parsers, config editors, and bash -n on every generated script
make lint     # ruff
make run      # open without root to look around
```

Run the app against a fake file tree with `VTT_ROOT=/path/to/tree` (and `VTT_LIBC=musl` to see the musl paths).

License: GPL-3.0-or-later, like ATT.
