# ============================================================
# Void Linux Tweak Tool - catalogue of colour themes and starter configs
# ============================================================
"""Where every theme file comes from. Each URL was checked against the upstream repository.

Nothing here is bundled: theme files are downloaded on the user's machine from the
official repository of each colour scheme, under that repository's license.
"""

RAW = "https://raw.githubusercontent.com"

# source repository -> license (shown to the user before downloading)
LICENSES = {
    "catppuccin": "MIT",
    "dracula": "MIT",
    "rose-pine": "MIT",
    "folke/tokyonight.nvim": "Apache-2.0",
    "alacritty/alacritty-theme": "Apache-2.0",
    "kovidgoyal/kitty-themes": "GPL-3.0",
    "nordtheme": "MIT",
}

# app -> (title, package that provides it)
APPS = {
    "alacritty": ("Alacritty", "alacritty"),
    "kitty": ("kitty", "kitty"),
    "foot": ("foot", "foot"),
    "btop": ("btop", "btop"),
    "rofi": ("rofi", "rofi"),
    "dunst": ("dunst", "dunst"),
    "zathura": ("zathura", "zathura"),
    "xfce4-terminal": ("Xfce Terminal", "xfce4-terminal"),
}


def _catppuccin(flavor):
    base = f"{RAW}/catppuccin"
    return {
        "alacritty": [f"{base}/alacritty/main/catppuccin-{flavor}.toml"],
        "kitty": [f"{base}/kitty/main/themes/{flavor}.conf"],
        "foot": [f"{base}/foot/main/themes/static/catppuccin-{flavor}.ini"],
        "btop": [f"{base}/btop/main/themes/catppuccin_{flavor}.theme"],
        # rofi: the palette first, then the layout that uses it
        "rofi": [f"{base}/rofi/main/themes/catppuccin-{flavor}.rasi", f"{base}/rofi/main/catppuccin-default.rasi"],
        "dunst": [f"{base}/dunst/main/themes/{flavor}.conf"],
        "zathura": [f"{base}/zathura/main/themes/catppuccin-{flavor}"],
        "xfce4-terminal": [f"{base}/xfce4-terminal/main/themes/catppuccin-{flavor}.theme"],
    }


def _rose_pine(variant):
    base = f"{RAW}/rose-pine"
    return {
        "alacritty": [f"{base}/alacritty/main/dist/{variant}.toml"],
        "kitty": [f"{base}/kitty/main/dist/{variant}.conf"],
        "foot": [f"{base}/foot/main/{variant}"],
        "btop": [f"{base}/btop/main/{variant}.theme"],
        "rofi": [f"{base}/rofi/main/{variant}.rasi"],
    }


def _tokyonight(variant):
    base = f"{RAW}/folke/tokyonight.nvim/main/extras"
    return {
        "alacritty": [f"{base}/alacritty/tokyonight_{variant}.toml"],
        "kitty": [f"{base}/kitty/tokyonight_{variant}.conf"],
        "foot": [f"{base}/foot/tokyonight_{variant}.ini"],
        "btop": [f"{base}/btop/tokyonight_{variant}.theme"],
        "dunst": [f"{base}/dunst/tokyonight_{variant}.dunstrc"],
        "zathura": [f"{base}/zathura/tokyonight_{variant}.zathurarc"],
        "xfce4-terminal": [f"{base}/xfceterm/tokyonight_{variant}.theme"],
    }


_AT = f"{RAW}/alacritty/alacritty-theme/master/themes"
_KT = f"{RAW}/kovidgoyal/kitty-themes/master/themes"
_DR = f"{RAW}/dracula"

# scheme name -> (sources text, {app: [urls]})
SCHEMES = {
    "Catppuccin Mocha": ("catppuccin", _catppuccin("mocha")),
    "Catppuccin Macchiato": ("catppuccin", _catppuccin("macchiato")),
    "Catppuccin Frappé": ("catppuccin", _catppuccin("frappe")),
    "Catppuccin Latte (light)": ("catppuccin", _catppuccin("latte")),
    "Dracula": ("dracula", {
        "alacritty": [f"{_DR}/alacritty/master/dracula.toml"],
        "kitty": [f"{_DR}/kitty/master/dracula.conf"],
        "foot": [f"{_DR}/foot/master/foot.ini"],
        "rofi": [f"{_DR}/rofi/main/theme/config1.rasi"],
        "dunst": [f"{_DR}/dunst/master/dunstrc"],
        "zathura": [f"{_DR}/zathura/master/zathurarc"],
        "xfce4-terminal": [f"{_DR}/xfce4-terminal/master/Dracula.theme"],
    }),
    "Rosé Pine": ("rose-pine", _rose_pine("rose-pine")),
    "Rosé Pine Moon": ("rose-pine", _rose_pine("rose-pine-moon")),
    "Rosé Pine Dawn (light)": ("rose-pine", _rose_pine("rose-pine-dawn")),
    "Tokyo Night": ("folke/tokyonight.nvim", _tokyonight("night")),
    "Tokyo Night Storm": ("folke/tokyonight.nvim", _tokyonight("storm")),
    "Tokyo Night Moon": ("folke/tokyonight.nvim", _tokyonight("moon")),
    "Tokyo Night Day (light)": ("folke/tokyonight.nvim", _tokyonight("day")),
    "Nord": ("nordtheme, alacritty/alacritty-theme, kovidgoyal/kitty-themes", {
        "alacritty": [f"{_AT}/nord.toml"],
        "kitty": [f"{_KT}/Nord.conf"],
        "xfce4-terminal": [f"{RAW}/nordtheme/xfce-terminal/develop/src/nord.theme"],
    }),
    "Gruvbox Dark": ("alacritty/alacritty-theme, kovidgoyal/kitty-themes", {
        "alacritty": [f"{_AT}/gruvbox_dark.toml"],
        "kitty": [f"{_KT}/gruvbox-dark.conf"],
    }),
    "Gruvbox Material": ("alacritty/alacritty-theme, kovidgoyal/kitty-themes", {
        "alacritty": [f"{_AT}/gruvbox_material_medium_dark.toml"],
        "kitty": [f"{_KT}/GruvboxMaterialDarkMedium.conf"],
    }),
    "Everforest": ("alacritty/alacritty-theme", {
        "alacritty": [f"{_AT}/everforest_dark_medium.toml"],
    }),
}


def all_urls():
    """Every theme URL (used by the tests)."""
    for _src, apps in SCHEMES.values():
        for urls in apps.values():
            yield from urls


# ── GRUB themes: (title, git repository, path inside it, install name, license) ──
GRUB_THEMES = [
    ("Catppuccin Mocha", "https://github.com/catppuccin/grub", "src/catppuccin-mocha-grub-theme",
     "catppuccin-mocha", "MIT"),
    ("Catppuccin Macchiato", "https://github.com/catppuccin/grub", "src/catppuccin-macchiato-grub-theme",
     "catppuccin-macchiato", "MIT"),
    ("Catppuccin Frappé", "https://github.com/catppuccin/grub", "src/catppuccin-frappe-grub-theme",
     "catppuccin-frappe", "MIT"),
    ("Catppuccin Latte", "https://github.com/catppuccin/grub", "src/catppuccin-latte-grub-theme",
     "catppuccin-latte", "MIT"),
    ("Dracula", "https://github.com/dracula/grub", "dracula", "dracula", "MIT"),
    ("Rosé Pine", "https://github.com/rose-pine/grub", ".", "rose-pine", "MIT"),
] + [
    (f"Void ({name})", "https://github.com/oSoWoSo/void-artwork", f"assets/grub/themes/{name}", f"void-{name}"
     if not name.startswith("void") else name, "CC-BY-4.0 (community artwork)")
    for name in ("void", "void-linux", "void2", "void3", "void4", "void5", "void6")
]


# ── Starter configs shipped by Void packages: program -> (package, [(candidates, dest, executable)]) ──
# candidates: system paths tried in order (globs allowed); dest relative to $HOME
STARTERS = {
    "i3": ("i3", [(["/etc/i3/config"], ".config/i3/config", False)]),
    "Sway": ("sway", [(["/etc/sway/config"], ".config/sway/config", False)]),
    "bspwm + sxhkd": ("bspwm", [
        (["/usr/share/doc/bspwm/examples/bspwmrc", "/usr/share/examples/bspwm/bspwmrc"],
         ".config/bspwm/bspwmrc", True),
        (["/usr/share/doc/bspwm/examples/sxhkdrc", "/usr/share/examples/bspwm/sxhkdrc"],
         ".config/sxhkd/sxhkdrc", False),
    ]),
    "river": ("river", [(["/usr/share/examples/river/init", "/usr/share/river/example/init"],
                         ".config/river/init", True)]),
    "niri": ("niri", [(["/usr/share/examples/niri/default-config.kdl"], ".config/niri/config.kdl", False)]),
    "awesome": ("awesome", [(["/etc/xdg/awesome/rc.lua"], ".config/awesome/rc.lua", False)]),
    "Openbox": ("openbox", [
        (["/etc/xdg/openbox/rc.xml"], ".config/openbox/rc.xml", False),
        (["/etc/xdg/openbox/menu.xml"], ".config/openbox/menu.xml", False),
        (["/etc/xdg/openbox/autostart"], ".config/openbox/autostart", True),
    ]),
    "labwc": ("labwc", [
        (["/usr/share/doc/labwc/rc.xml", "/usr/share/examples/labwc/rc.xml"], ".config/labwc/rc.xml", False),
        (["/usr/share/doc/labwc/menu.xml", "/usr/share/examples/labwc/menu.xml"], ".config/labwc/menu.xml", False),
        (["/usr/share/doc/labwc/autostart", "/usr/share/examples/labwc/autostart"],
         ".config/labwc/autostart", True),
    ]),
    "herbstluftwm": ("herbstluftwm", [(["/etc/xdg/herbstluftwm/autostart"],
                                        ".config/herbstluftwm/autostart", True)]),
    "Qtile": ("qtile", [(["/usr/lib/python3*/site-packages/libqtile/resources/default_config.py"],
                         ".config/qtile/config.py", False)]),
    "Waybar": ("Waybar", [
        (["/etc/xdg/waybar/config.jsonc", "/etc/xdg/waybar/config"], ".config/waybar/config.jsonc", False),
        (["/etc/xdg/waybar/style.css"], ".config/waybar/style.css", False),
    ]),
    "polybar": ("polybar", [(["/etc/polybar/config.ini"], ".config/polybar/config.ini", False)]),
    "dunst": ("dunst", [(["/etc/dunst/dunstrc", "/etc/xdg/dunst/dunstrc"], ".config/dunst/dunstrc", False)]),
    "picom": ("picom", [(["/usr/share/examples/picom/picom.sample.conf", "/etc/xdg/picom.conf"],
                         ".config/picom/picom.conf", False)]),
    "foot": ("foot", [(["/etc/xdg/foot/foot.ini"], ".config/foot/foot.ini", False)]),
    "kitty": ("kitty", [(["/usr/share/examples/kitty/kitty.conf"], ".config/kitty/kitty.conf", False)]),
}

# wallpaper line added to window manager configs (points at the wallpaper chosen in VTT)
WALL = "~/.local/share/void-tweak-tool/wallpaper"
WALLPAPER_HOOKS = {
    ".config/i3/config": f"exec --no-startup-id feh --no-fehbg --bg-fill {WALL}",
    ".config/sway/config": f"output * bg {WALL} fill",
    ".config/bspwm/bspwmrc": f"feh --no-fehbg --bg-fill {WALL} &",
    ".config/openbox/autostart": f"feh --no-fehbg --bg-fill {WALL} &",
    ".config/herbstluftwm/autostart": f"feh --no-fehbg --bg-fill {WALL} &",
    ".config/labwc/autostart": f"swaybg -m fill -i {WALL} >/dev/null 2>&1 &",
    ".config/river/init": f"riverctl spawn \"swaybg -m fill -i {WALL}\"",
    ".config/niri/config.kdl": f"spawn-at-startup \"sh\" \"-c\" \"swaybg -m fill -i {WALL}\"",
}
