# ============================================================
# Void Linux Tweak Tool - desktop definitions
# ============================================================
"""Desktop environments and window managers available in the Void repositories.

Every name here was checked against void-packages/srcpkgs.
"""

X11_BASE = ["xorg-minimal", "xorg-fonts", "xf86-input-libinput", "mesa-dri", "setxkbmap", "xrandr"]
SESSION_BASE = ["dbus", "elogind", "polkit", "xdg-user-dirs", "xdg-utils", "gvfs", "udisks2"]
WAYLAND_BASE = ["mesa-dri", "xorg-server-xwayland", "xdg-desktop-portal", "xdg-desktop-portal-wlr",
                "wl-clipboard", "grim", "slurp"]

# id, title, kind (Full desktop / X11 window manager / Wayland compositor), description,
# packages, suggested display manager
DESKTOPS = [
    ("xfce", "Xfce", "Full desktop", "Light, stable and traditional. A safe default.",
     X11_BASE + ["xfce4", "xfce4-plugins", "xfce4-pulseaudio-plugin", "network-manager-applet"], "lightdm"),
    ("plasma", "KDE Plasma", "Full desktop", "Feature-rich and highly configurable. Wayland and X11.",
     ["xorg-minimal", "xorg-fonts", "mesa-dri", "kde-plasma", "kde-baseapps", "xdg-desktop-portal-kde"], "sddm"),
    ("gnome", "GNOME", "Full desktop", "Modern, simple workflow. Wayland first.",
     ["xorg-minimal", "xorg-fonts", "mesa-dri", "gnome-core", "gnome-apps"], "gdm"),
    ("mate", "MATE", "Full desktop", "The classic GNOME 2 layout, continued.",
     X11_BASE + ["mate", "mate-extra", "network-manager-applet"], "lightdm"),
    ("cinnamon", "Cinnamon", "Full desktop", "Familiar, Windows-like layout from Linux Mint.",
     X11_BASE + ["cinnamon-all"], "lightdm"),
    ("lxqt", "LXQt", "Full desktop", "Light Qt desktop.",
     X11_BASE + ["lxqt", "network-manager-applet"], "sddm"),
    ("lxde", "LXDE", "Full desktop", "Very light GTK desktop for old hardware.",
     X11_BASE + ["lxde"], "lightdm"),
    ("budgie", "Budgie", "Full desktop", "Clean, elegant desktop from Solus.",
     X11_BASE + ["budgie-desktop"], "lightdm"),
    ("enlightenment", "Enlightenment", "Full desktop", "Unusual and fast, with lots of effects.",
     X11_BASE + ["enlightenment", "terminology"], "lightdm"),
    ("i3", "i3", "X11 window manager", "Popular tiling window manager.",
     X11_BASE + ["i3", "i3status", "i3lock", "dmenu", "alacritty", "dunst", "feh", "picom"], "lightdm"),
    ("bspwm", "bspwm", "X11 window manager", "Tiling WM driven by sxhkd key bindings.",
     X11_BASE + ["bspwm", "sxhkd", "polybar", "rofi", "alacritty", "dunst", "feh", "picom"], "lightdm"),
    ("openbox", "Openbox", "X11 window manager", "Stacking WM with a right-click menu.",
     X11_BASE + ["openbox", "obconf", "tint2", "lxappearance", "alacritty", "feh"], "lightdm"),
    ("awesome", "awesome", "X11 window manager", "Tiling WM configured in Lua.",
     X11_BASE + ["awesome", "alacritty"], "lightdm"),
    ("qtile", "Qtile", "X11 window manager", "Tiling WM configured in Python.",
     X11_BASE + ["qtile", "alacritty", "rofi"], "lightdm"),
    ("herbstluftwm", "herbstluftwm", "X11 window manager", "Manual tiling WM.",
     X11_BASE + ["herbstluftwm", "dmenu", "alacritty"], "lightdm"),
    ("sway", "Sway", "Wayland compositor", "i3-compatible tiling for Wayland.",
     WAYLAND_BASE + ["sway", "swaybg", "swaylock", "swayidle", "Waybar", "wofi", "foot", "mako"], "greetd"),
    ("niri", "niri", "Wayland compositor", "Scrollable tiling compositor.",
     WAYLAND_BASE + ["niri", "xwayland-satellite", "Waybar", "fuzzel", "alacritty", "mako"], "greetd"),
    ("river", "river", "Wayland compositor", "Dynamic tiling compositor.",
     WAYLAND_BASE + ["river", "Waybar", "fuzzel", "foot", "mako"], "greetd"),
    ("labwc", "labwc", "Wayland compositor", "Openbox-like stacking compositor.",
     WAYLAND_BASE + ["labwc", "Waybar", "fuzzel", "foot", "mako", "swaybg"], "greetd"),
    ("wayfire", "Wayfire", "Wayland compositor", "3D effects compositor (wobbly windows, cube).",
     WAYLAND_BASE + ["wayfire", "foot", "mako"], "greetd"),
]


def post_install_lines():
    """Services every desktop needs on Void."""
    import functions as fn
    lines = []
    for service in ("dbus", "polkitd"):
        lines += fn.sv_enable_cmd(service)
    lines.append("echo 'Desktop installed. Pick a display manager on the Display manager page, or start "
                 "it from a tty.'")
    return lines
