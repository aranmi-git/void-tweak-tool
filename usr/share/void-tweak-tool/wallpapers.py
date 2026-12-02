# ============================================================
# Void Linux Tweak Tool - wallpapers (logic)
# ============================================================
"""Find wallpapers, download optional packs, and set a wallpaper on any desktop."""

import hashlib
import os

import functions as fn

BUNDLED = os.path.join(fn.BASE_DIR, "wallpapers")
DOWNLOADS = "/usr/share/backgrounds/void-tweak-tool-downloads"
USER_LINK = ".local/share/void-tweak-tool/wallpaper"   # relative to $HOME
LOGIN_COPY = "/usr/share/backgrounds/void-tweak-tool-login"
LIGHTDM_GTK = "/etc/lightdm/lightdm-gtk-greeter.conf"
THUMB_DIR = "/var/cache/void-tweak-tool/thumbs" if fn.is_root() else os.path.expanduser(
    "~/.cache/void-tweak-tool/thumbs")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")

# Packs downloaded on request from their own repositories (never bundled).
# id, title, git url, sparse patterns, license text, note
DOWNLOAD_PACKS = [
    ("void-artwork-community", "Void community artwork", "https://github.com/oSoWoSo/void-artwork",
     ["/assets/hires/", "/LICENSE", "/README.md"],
     "CC-BY-4.0 (repository). Some images were collected from DeviantArt and wallpaper sites; "
     "the README credits the artists.", "About 114 high-resolution Void Linux wallpapers."),
    ("voidwall", "voidwall", "https://github.com/mngshm/voidwall",
     ["/assets/walls/", "/LICENSE", "/README.md"],
     "CC-BY-4.0 (repository); credits in the README.", "13 Void Linux wallpapers."),
    ("tokyo-night", "Tokyo Night", "https://github.com/tokyo-night/wallpapers",
     ["/LICENSE.txt", "/README.md", "*_{res}.png", "*_{res}.jpg"],
     "MIT (repository); community-contributed images.", "Night, Storm and Light variants at one resolution."),
    ("rose-pine", "Rosé Pine", "https://github.com/rose-pine/wallpapers",
     ["/illustration/", "/generative/", "/photography/", "/os/", "/LICENSE", "/README.md"],
     "CC0-1.0 (repository); the photographs are CC BY-SA 4.0. The anime, manga and Minecraft folders are "
     "left out because the repository does not own them.", "Illustrations, generative art, photos, OS logos."),
    ("dracula", "Dracula", "https://github.com/dracula/wallpaper",
     ["/first-collection/", "/second-collection/", "/LICENSE", "/README.md"],
     "MIT (repository). The README says some material came from Freepik, Unsplash and Shutterstock: "
     "for personal use only.", "Dark wallpapers with distro and app logos."),
]
RESOLUTIONS = ["1920x1080", "2560x1440", "3840x2160"]

# xbps packages with wallpapers (title, packages, description)
XBPS_PACKS = [
    ("Void official artwork", ["void-artwork"], "Void's splash images and logo (public domain)."),
    ("GNOME backgrounds", ["gnome-backgrounds"], "The GNOME desktop's wallpapers."),
    ("KDE Plasma wallpapers", ["plasma-workspace-wallpapers"], "Every wallpaper from KDE Plasma."),
    ("MATE backgrounds", ["mate-backgrounds"], "Backgrounds from the MATE desktop."),
]
TOOLS = [
    ("feh", ["feh"], "Sets the wallpaper on X11 window managers (i3, bspwm, Openbox…)."),
    ("swaybg", ["swaybg"], "Sets the wallpaper on Wayland compositors (Sway, niri, river, labwc…)."),
    ("swww", ["swww"], "Animated wallpaper transitions on Wayland."),
    ("Variety", ["variety"], "Changes the wallpaper on a timer, from local folders or online sources."),
    ("nitrogen", ["nitrogen"], "Graphical wallpaper picker for X11."),
]


# ── Finding wallpapers ──

def collection_roots():
    """[(group, directory)] to scan, most useful first."""
    roots = [("Void Linux Tweak Tool", BUNDLED), ("Downloaded packs", fn.p(DOWNLOADS))]
    for path in ("/usr/share/void-artwork", "/usr/share/backgrounds", "/usr/share/wallpapers"):
        roots.append(("System", fn.p(path)))
    for sub in ("Pictures/Wallpapers", "Pictures/wallpapers", "Wallpapers", "Pictures"):
        roots.append(("Your files", os.path.join(fn.home, sub)))
    return roots


def _images_in(directory, max_depth=5):
    found = []
    base_depth = directory.rstrip("/").count("/")
    for dirpath, dirs, files in os.walk(directory, followlinks=True):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        if dirpath.count("/") - base_depth >= max_depth:
            dirs[:] = []
        for name in sorted(files):
            if name.lower().endswith(IMAGE_EXT) and "thumb" not in name.lower():
                found.append(os.path.join(dirpath, name))
    return found


def collections():
    """{label: [image paths]}: one entry per folder that holds wallpapers, no image listed twice."""
    result = {}
    seen_dirs, seen_images = set(), set()
    for group, root in collection_roots():
        real_root = os.path.realpath(root)
        if not os.path.isdir(root) or real_root in seen_dirs:
            continue
        seen_dirs.add(real_root)
        entries = [(os.path.basename(root), [os.path.join(root, f) for f in sorted(os.listdir(root))
                                             if f.lower().endswith(IMAGE_EXT)])]
        order = {"vtt-originals": 0, "sheepla": 1, "lisp-alien": 2}
        for child in sorted(os.listdir(root), key=lambda c: (order.get(c, 9), c.lower())):
            path = os.path.join(root, child)
            if child.startswith(".") or not os.path.isdir(path) or os.path.realpath(path) in seen_dirs:
                continue
            seen_dirs.add(os.path.realpath(path))
            entries.append((child, _images_in(path)))
        for name, images in entries:
            fresh = [x for x in images if os.path.realpath(x) not in seen_images]
            seen_images.update(os.path.realpath(x) for x in fresh)
            if fresh:
                result.setdefault(f"{group}: {name}", []).extend(fresh)
    return result


def thumbnail(path, width=320, height=180):
    """Path of a cached PNG thumbnail (created when missing). Runs in a worker thread."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    try:
        stamp = os.stat(path).st_mtime
    except OSError:
        return None
    key = hashlib.sha1(f"{path}:{stamp}:{width}".encode()).hexdigest()
    out = os.path.join(THUMB_DIR, key + ".png")
    if os.path.exists(out):
        return out
    try:
        os.makedirs(THUMB_DIR, exist_ok=True)
        pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, width, height, True)
        pix.savev(out, "png", [], [])
        return out
    except Exception as err:  # broken or unsupported image: skip it
        fn.log_debug(f"thumbnail {path}: {err}")
        return None


# ── Download packs ──

def pack_dir(pack_id):
    """Install folder of a downloaded pack."""
    return f"{DOWNLOADS}/{pack_id}"


def pack_installed(pack_id):
    """True when the pack folder holds images."""
    path = fn.p(pack_dir(pack_id))
    return os.path.isdir(path) and bool(_images_in(path, 3)[:1])


def pack_steps(pack_id, resolution="1920x1080"):
    """Shell steps that sparse-clone only the wanted folders of a pack."""
    _pid, title, url, patterns, _lic, _note = next(p for p in DOWNLOAD_PACKS if p[0] == pack_id)
    if resolution not in RESOLUTIONS:
        raise ValueError(resolution)
    pats = " ".join(fn.shell_quote(x.replace("{res}", resolution)) for x in patterns)
    dest = pack_dir(pack_id)
    steps = []
    if not fn.which("git") and not fn.is_installed("git"):
        steps.append(("Install git", [fn.xi("git")]))
    steps += [
        (f"Download {title} (only the listed folders)", [
            "tmp=$(mktemp -d)",
            "trap 'rm -rf \"$tmp\"' EXIT",
            f"git clone --quiet --depth 1 --filter=blob:none --sparse {url} \"$tmp/repo\"",
            f"git -C \"$tmp/repo\" sparse-checkout set --no-cone {pats}",
            "rm -rf \"$tmp/repo/.git\"",
        ]),
        (f"Install into {dest}", [
            f"rm -rf {dest}", f"mkdir -p {dest}",
            f"cp -r \"$tmp/repo/.\" {dest}/",
            f"chmod -R a+rX {dest}",
            f"echo \"$(find {dest} -type f \\( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' \\) | wc -l) "
            f"images in {dest}\"",
        ]),
    ]
    return steps


def pack_remove_steps(pack_id):
    """Delete a downloaded pack."""
    return [(f"Delete {pack_dir(pack_id)}", [f"rm -rf {pack_dir(pack_id)}"])]


# ── Setting the wallpaper ──

METHODS = [
    ("auto", "Detect automatically"),
    ("xfce", "Xfce"),
    ("plasma", "KDE Plasma"),
    ("gnome", "GNOME / Budgie"),
    ("cinnamon", "Cinnamon"),
    ("mate", "MATE"),
    ("lxqt", "LXQt (pcmanfm-qt)"),
    ("lxde", "LXDE (pcmanfm)"),
    ("sway", "Sway"),
    ("swaybg", "Other Wayland compositor (swaybg)"),
    ("feh", "X11 window manager (feh)"),
]


def detect_method():
    """Best wallpaper method for the user's session."""
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    for key, method in (("xfce", "xfce"), ("kde", "plasma"), ("plasma", "plasma"), ("gnome", "gnome"),
                        ("budgie", "gnome"), ("unity", "gnome"), ("cinnamon", "cinnamon"), ("x-cinnamon", "cinnamon"),
                        ("mate", "mate"), ("lxqt", "lxqt"), ("lxde", "lxde"), ("sway", "sway")):
        if key in desktop:
            return method
    if fn.is_wayland():
        return "swaybg"
    return "feh"


def method_command(method, path):
    """(command list, detach, package needed) for a method."""
    uri = "file://" + path
    xfce = ("p=$(xfconf-query -c xfce4-desktop -l | grep 'last-image$'); "
            "[ -n \"$p\" ] || p=/backdrop/screen0/monitor0/workspace0/last-image; "
            "for k in $p; do xfconf-query -c xfce4-desktop -p \"$k\" -n -t string -s \"$1\"; done")
    table = {
        "xfce": (["sh", "-c", xfce, "sh", path], False, "xfconf"),
        "plasma": (["plasma-apply-wallpaperimage", path], False, "plasma-workspace"),
        "gnome": (["sh", "-c", "gsettings set org.gnome.desktop.background picture-uri \"$1\" && "
                   "gsettings set org.gnome.desktop.background picture-uri-dark \"$1\" ; "
                   "gsettings set org.gnome.desktop.background picture-options zoom", "sh", uri], False, None),
        "cinnamon": (["gsettings", "set", "org.cinnamon.desktop.background", "picture-uri", uri], False, None),
        "mate": (["gsettings", "set", "org.mate.background", "picture-filename", path], False, None),
        "lxqt": (["pcmanfm-qt", "--set-wallpaper", path, "--wallpaper-mode", "zoom"], False, "pcmanfm-qt"),
        "lxde": (["pcmanfm", "--set-wallpaper", path, "--wallpaper-mode", "crop"], False, "pcmanfm"),
        "sway": (["swaymsg", "output", "*", "bg", path, "fill"], False, "sway"),
        "swaybg": (["swaybg", "-m", "fill", "-i", path], True, "swaybg"),
        "feh": (["feh", "--bg-fill", path], False, "feh"),
    }
    return table[method]


def link_path(user=None):
    """~/.local/share/void-tweak-tool/wallpaper for the user."""
    return os.path.join(fn.user_home(user or fn.sudo_username), USER_LINK)


def update_link(path, user=None):
    """Point the user's stable wallpaper link (used by window manager configs) at path."""
    link = link_path(user)
    os.makedirs(os.path.dirname(link), exist_ok=True)
    for directory in (os.path.dirname(os.path.dirname(link)), os.path.dirname(link)):
        fn.chown_to_user(directory, user)
    if os.path.lexists(link):
        os.remove(link)
    os.symlink(path, link)
    try:
        os.lchown(link, *_uid_gid(user))
    except OSError:
        pass
    return link


def _uid_gid(user):
    import pwd
    info = pwd.getpwnam(user or fn.sudo_username)
    return info.pw_uid, info.pw_gid


def set_wallpaper(path, method="auto", user=None):
    """Set the wallpaper as the user. Returns (ok, message)."""
    if method == "auto":
        method = detect_method()
    try:
        update_link(path, user)
    except OSError as err:
        fn.log_warn(f"wallpaper link: {err}")
    cmd, detach, package = method_command(method, path)
    if not fn.which(cmd[0]) and cmd[0] not in ("sh",):
        hint = f" Install {package} first." if package else ""
        return False, f"{cmd[0]} is not installed.{hint}"
    if method == "swaybg":
        fn.run_as_user(["pkill", "-x", "swaybg"], user)
    rc, out = fn.run_as_user(cmd, user, detach=detach)
    if rc == 0:
        fn.log_success(f"wallpaper set with {method}: {path}")
        return True, f"Wallpaper set ({dict(METHODS)[method]})."
    fn.log_error(f"wallpaper ({method}) failed: {out}")
    return False, out or f"{cmd[0]} failed (exit {rc})."


def login_background_steps(path):
    """Copy the image to a world-readable place and set it for the LightDM GTK greeter."""
    ext = os.path.splitext(path)[1].lower() or ".png"
    target = f"{LOGIN_COPY}{ext}"
    expr = fn.shell_quote(f"s|^#\\?background=.*|background={target}|")
    return [
        ("Copy the image where the login screen can read it",
         [f"install -m 644 {fn.shell_quote(path)} {target}"]),
        ("Set it in lightdm-gtk-greeter.conf", [
            f"[ -f {LIGHTDM_GTK} ] || printf '[greeter]\\n' > {LIGHTDM_GTK}",
            f"cp {LIGHTDM_GTK} {LIGHTDM_GTK}.vtt-$(date +%Y%m%d-%H%M%S).bak",
            f"if grep -q '^#\\?background=' {LIGHTDM_GTK}; then sed -i {expr} {LIGHTDM_GTK}; "
            f"else sed -i '/^\\[greeter\\]/a background={target}' {LIGHTDM_GTK}; fi",
            f"grep '^background=' {LIGHTDM_GTK}",
        ]),
    ]
