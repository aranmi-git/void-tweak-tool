# ============================================================
# Void Linux Tweak Tool - Software page
# ============================================================
"""Curated applications, Flatpak, and restricted packages through xbps-src."""

import os
import re

from gi.repository import Gtk

import functions as fn
import repos
import runner
import ui


def _group_lines(group, services):
    user = fn.shell_quote(fn.sudo_username)
    lines = [f"getent group {group} >/dev/null && usermod -aG {group} {user} || true"]
    for service in services:
        lines += fn.sv_enable_cmd(service)
    lines.append(f"echo 'Log out and back in so the {group} group applies.'")
    return lines


def _multilib_nonfree():
    return repos.ensure_repo_steps("void-repo-nonfree", "void-repo-multilib", "void-repo-multilib-nonfree")


def _multilib():
    return repos.ensure_repo_steps("void-repo-multilib")


# category -> [(title, description, packages, kwargs)]
def catalogue():
    """Curated software, every name checked against void-packages."""
    glibc64 = fn.is_x86_64_glibc()
    cats = {
        "Web browsers": [
            ("Firefox", "Mozilla's browser.", ["firefox"], {}),
            ("Chromium", "Open-source base of Chrome.", ["chromium"], {}),
            ("Falkon", "Light Qt browser from KDE.", ["falkon"], {}),
            ("qutebrowser", "Keyboard-driven browser.", ["qutebrowser"], {}),
        ],
        "Office and documents": [
            ("LibreOffice", "Full office suite.", ["libreoffice"], {}),
            ("AbiWord + Gnumeric", "Light word processor and spreadsheet.", ["abiword", "gnumeric"], {}),
            ("Evince", "PDF and document viewer.", ["evince"], {}),
            ("Zathura", "Minimal, keyboard-driven PDF viewer.", ["zathura", "zathura-pdf-mupdf"], {}),
        ],
        "Internet": [
            ("Thunderbird", "Mail and calendar.", ["thunderbird"], {}),
            ("Telegram", "Messenger.", ["telegram-desktop"], {}),
            ("qBittorrent", "BitTorrent client.", ["qbittorrent"], {}),
            ("FileZilla", "FTP / SFTP client.", ["filezilla"], {}),
            ("Syncthing", "Sync folders between your devices.", ["syncthing"], {}),
        ],
        "Audio and video": [
            ("VLC", "Plays everything.", ["vlc"], {}),
            ("mpv + Celluloid", "Lean player with a GTK front end.", ["mpv", "celluloid"], {}),
            ("OBS Studio", "Screen recording and streaming.", ["obs"], {}),
            ("Kdenlive", "Video editor.", ["kdenlive"], {}),
            ("Audacious", "Music player.", ["audacious"], {}),
        ],
        "Graphics": [
            ("GIMP", "Photo editing.", ["gimp"], {}),
            ("Inkscape", "Vector drawing.", ["inkscape"], {}),
            ("Krita", "Digital painting.", ["krita"], {}),
            ("darktable", "RAW photo workflow.", ["darktable"], {}),
            ("Blender", "3D creation suite.", ["blender"], {}),
        ],
        "Development": [
            ("Build essentials", "Compilers and tools to build software (base-devel).", ["base-devel", "git"], {}),
            ("Neovim", "Modern Vim.", ["neovim"], {}),
            ("Visual Studio Code (OSS)", "Code - OSS editor.", ["vscode"], {}),
            ("Geany", "Light IDE.", ["geany"], {}),
            ("Docker", "Containers. Enables the docker service and adds you to group docker.",
             ["docker", "docker-compose"], {"post_install": _group_lines("docker", ["docker"])}),
            ("Virtual machines", "QEMU + libvirt + virt-manager. Enables libvirt services and group libvirt.",
             ["virt-manager", "libvirt", "qemu"],
             {"post_install": _group_lines("libvirt", ["dbus", "libvirtd", "virtlockd", "virtlogd"])}),
        ],
        "System tools": [
            ("btop + htop", "Process and resource monitors.", ["btop", "htop"], {}),
            ("fastfetch", "System information in the terminal.", ["fastfetch"], {}),
            ("GParted", "Partition editor.", ["gparted"], {}),
            ("Timeshift", "System snapshots (rsync or btrfs).", ["timeshift"], {}),
            ("KeePassXC", "Password manager.", ["keepassxc"], {}),
            ("Archive tools", "7-Zip, zip and unzip with a GUI.", ["p7zip", "zip", "unzip", "file-roller"], {}),
        ],
    }
    if glibc64:
        cats["Gaming"] = [
            ("Steam", "Needs nonfree + multilib repositories (enabled automatically) and 32-bit graphics "
             "drivers (Drivers page).", ["steam"], {"pre_install": _multilib_nonfree}),
            ("Wine", "Run Windows programs, 32 and 64-bit.", ["wine", "wine-32bit", "winetricks"],
             {"pre_install": _multilib}),
            ("Lutris", "Game launcher for Wine, emulators and more.", ["lutris"], {}),
            ("GameMode + MangoHud", "Performance mode and FPS overlay.", ["gamemode", "MangoHud"], {}),
        ]
    return cats


FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"


def flatpak_post():
    """Add Flathub system-wide."""
    return [f"flatpak remote-add --if-not-exists flathub {FLATHUB}",
            "flatpak remotes",
            "echo 'Log out and back in so Flatpak apps appear in your menu.'"]


VP_DIR_NAME = "void-packages"


def xbps_src_setup_steps():
    """Clone void-packages as the user, bootstrap, and allow restricted packages."""
    user = fn.sudo_username
    vp = os.path.join(fn.home, VP_DIR_NAME)
    as_user = f"runuser -u {fn.shell_quote(user)} --"
    return [
        ("Install git", [fn.xi("git")]),
        (f"Clone void-packages to {vp}", [
            f"[ -d {fn.shell_quote(vp)}/.git ] && echo 'already cloned' || "
            f"{as_user} git clone --depth 1 https://github.com/void-linux/void-packages.git {fn.shell_quote(vp)}"]),
        ("Allow restricted packages", [
            f"cd {fn.shell_quote(vp)}",
            f"grep -q '^XBPS_ALLOW_RESTRICTED=yes' etc/conf 2>/dev/null || "
            f"{as_user} sh -c \"echo XBPS_ALLOW_RESTRICTED=yes >> etc/conf\""]),
        ("Bootstrap the build environment (downloads a chroot, takes a while)", [
            f"cd {fn.shell_quote(vp)}", f"{as_user} ./xbps-src binary-bootstrap"]),
    ]


def xbps_src_build_steps(package):
    """Build a package with xbps-src and install it from the local repository."""
    user = fn.sudo_username
    vp = os.path.join(fn.home, VP_DIR_NAME)
    qpkg = fn.shell_quote(package)
    return [
        ("Update void-packages", [f"cd {fn.shell_quote(vp)}",
                                  f"runuser -u {fn.shell_quote(user)} -- git pull --ff-only || true"]),
        (f"Build {package}", [f"cd {fn.shell_quote(vp)}",
                              f"runuser -u {fn.shell_quote(user)} -- ./xbps-src pkg {qpkg}"]),
        (f"Install {package} from the local repository", [
            f"xbps-install -y --repository={fn.shell_quote(vp + '/hostdir/binpkgs')} "
            f"--repository={fn.shell_quote(vp + '/hostdir/binpkgs/nonfree')} {qpkg}"]),
    ]


def build(win):
    """Build the Software page."""
    outer, box = ui.page("Software", "Popular applications from the Void repositories, plus Flatpak and "
                                     "packages that Void may not redistribute.")
    cards = []
    for category, items in catalogue().items():
        sec = ui.section(box, category)
        grid = ui.flow()
        sec.append(grid)
        for title, desc, packages, kwargs in items:
            card = ui.PackageCard(win, title, desc, packages, **kwargs)
            grid.append(card.widget)
            cards.append(card)

    fsec = ui.section(box, "Flatpak")
    flat = ui.PackageCard(win, "Flatpak + Flathub", "Sandboxed apps from Flathub, next to xbps packages.",
                          ["flatpak"], post_install=flatpak_post())
    fsec.append(flat.widget)
    cards.append(flat)

    rsec = ui.section(box, "Restricted packages (xbps-src)",
                      "Some software (for example Spotify, Discord on some arches, or proprietary fonts) has a "
                      "license that lets Void ship the build recipe but not the package. xbps-src builds it on "
                      "your machine.")
    vp_status = ui.pill()
    rsec.append(ui.row("void-packages", f"~/{VP_DIR_NAME} for {fn.sudo_username}", vp_status,
                       ui.button("Set up", lambda: runner.run_task(win, "Set up xbps-src", xbps_src_setup_steps(),
                                                                   on_done=lambda ok: refresh()))))
    build_btn = ui.button("Build and install…", lambda: ui.ask_text(
        win, "Build with xbps-src", "Package name from void-packages/srcpkgs (e.g. spotify):",
        lambda name: build_package(name)))

    def build_package(name):
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$", name):
            ui.message(win, "Invalid name", f"'{name}' is not a package name.")
            return
        runner.run_task(win, f"Build {name}", xbps_src_build_steps(name))
    build_btn.set_halign(Gtk.Align.END)
    rsec.append(build_btn)

    def refresh():
        fn.invalidate_pkg_cache()
        for card in cards:
            card.refresh()
        ready = os.path.isfile(os.path.join(fn.home, VP_DIR_NAME, "xbps-src"))
        ui.set_pill(vp_status, "ready" if ready else "not set up", "ok" if ready else "off")
        build_btn.set_sensitive(ready)

    outer.vtt_refresh = refresh
    refresh()
    return outer
