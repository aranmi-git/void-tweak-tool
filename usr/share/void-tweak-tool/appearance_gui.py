# ============================================================
# Void Linux Tweak Tool - Appearance page
# ============================================================
"""Themes, icons, cursors, fonts and font rendering."""

import os

from gi.repository import Gtk

import functions as fn
import grub_themes
import runner
import ui
from dotfiles_data import GRUB_THEMES

FONTCONF_AVAIL = "/usr/share/fontconfig/conf.avail"
FONTCONF_D = "/etc/fonts/conf.d"
FONT_OPTIONS = [
    ("70-no-bitmaps.conf", "Disable bitmap fonts", "Sharper text in browsers; recommended by the Void handbook."),
    ("10-sub-pixel-rgb.conf", "Sub-pixel rendering (RGB)", "Smoother text on most LCD screens."),
    ("11-lcdfilter-default.conf", "LCD filter", "Reduces colour fringes from sub-pixel rendering."),
    ("10-hinting-slight.conf", "Slight hinting", "Crisper glyphs with little distortion."),
]


def installed_themes():
    """GTK themes (with a gtk-3.0 folder)."""
    names = set()
    for base in ("/usr/share/themes", os.path.join(fn.home, ".themes"), os.path.join(fn.home, ".local/share/themes")):
        try:
            for name in os.listdir(fn.p(base)):
                if os.path.isdir(os.path.join(fn.p(base), name, "gtk-3.0")):
                    names.add(name)
        except OSError:
            pass
    return sorted(names) or ["Adwaita"]


def installed_icons():
    """(icon themes, cursor themes)."""
    icons, cursors = set(), set()
    for base in ("/usr/share/icons", os.path.join(fn.home, ".icons"), os.path.join(fn.home, ".local/share/icons")):
        try:
            for name in os.listdir(fn.p(base)):
                path = os.path.join(fn.p(base), name)
                if os.path.isdir(os.path.join(path, "cursors")):
                    cursors.add(name)
                if os.path.isfile(os.path.join(path, "index.theme")) and name not in ("default", "hicolor", "locolor"):
                    if any(os.path.isdir(os.path.join(path, d)) for d in os.listdir(path) if d != "cursors"):
                        icons.add(name)
        except OSError:
            pass
    return sorted(icons) or ["Adwaita"], sorted(cursors) or ["Adwaita"]


def gtk_settings_path(version):
    """~/.config/gtk-X.0/settings.ini of the real user."""
    return os.path.join(fn.home, ".config", f"gtk-{version}.0", "settings.ini")


def apply_gtk_settings(theme, icons, cursor, dark):
    """Write gtk-3.0 and gtk-4.0 settings.ini for the user."""
    for version in ("3", "4"):
        path = gtk_settings_path(version)
        text = ""
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except OSError:
            pass
        for key, value in (("gtk-theme-name", theme), ("gtk-icon-theme-name", icons),
                           ("gtk-cursor-theme-name", cursor),
                           ("gtk-application-prefer-dark-theme", "true" if dark else "false")):
            text = fn.ini_set_text(text, "Settings", key, value)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        for owned in (os.path.dirname(os.path.dirname(path)), os.path.dirname(path), path):
            fn.chown_to_user(owned)
        fn.log_success(f"wrote {path}")
    cursor_index = os.path.join(fn.home, ".icons", "default", "index.theme")
    os.makedirs(os.path.dirname(cursor_index), exist_ok=True)
    with open(cursor_index, "w", encoding="utf-8") as handle:
        handle.write(f"[Icon Theme]\nInherits={cursor}\n")
    for owned in (os.path.join(fn.home, ".icons"), os.path.dirname(cursor_index), cursor_index):
        fn.chown_to_user(owned)


def build(win):
    """Build the Appearance page."""
    outer, box = ui.page("Appearance", "Themes, icons, cursors and fonts from the Void repositories.")
    cards = []

    def grid_section(title, desc, items):
        sec = ui.section(box, title, desc)
        grid = ui.flow()
        sec.append(grid)
        for name, text, pkgs in items:
            card = ui.PackageCard(win, name, text, pkgs)
            grid.append(card.widget)
            cards.append(card)

    grid_section("GTK themes", "", [
        ("Arc", "Flat theme with transparent elements.", ["arc-theme"]),
        ("Adapta", "Material-inspired theme.", ["Adapta"]),
        ("Numix", "Modern flat theme.", ["numix-themes"]),
        ("Breeze GTK", "KDE's look for GTK apps.", ["breeze-gtk"]),
        ("Matcha", "Flat theme with green accents.", ["matcha"]),
        ("Yaru", "Ubuntu's theme.", ["yaru"]),
        ("GNOME extra themes", "HighContrast and Adwaita for GTK 2.", ["gnome-themes-extra"]),
    ])
    grid_section("Icons and cursors", "", [
        ("Papirus", "Large, colourful icon set.", ["papirus-icon-theme"]),
        ("Arc icons", "Companion icons for Arc.", ["arc-icon-theme"]),
        ("Breeze icons", "KDE's icons.", ["breeze-icons"]),
        ("Faba", "Flat icon set.", ["faba-icon-theme"]),
        ("Adwaita", "GNOME's icons and cursors.", ["adwaita-icon-theme"]),
        ("Vanilla DMZ cursors", "Classic cursors.", ["xcursor-vanilla-dmz", "xcursor-vanilla-dmz-aa"]),
    ])
    grid_section("Fonts", "", [
        ("Noto", "Covers almost every script, with colour emoji.", ["noto-fonts-ttf", "noto-fonts-emoji"]),
        ("Noto CJK", "Chinese, Japanese and Korean.", ["noto-fonts-cjk"]),
        ("Microsoft-compatible", "Liberation fonts metric-compatible with Arial, Times, Courier.",
         ["liberation-fonts-ttf", "dejavu-fonts-ttf"]),
        ("Inter + Roboto + IBM Plex", "Popular UI fonts.", ["font-inter", "fonts-roboto-ttf", "font-ibm-plex-ttf"]),
        ("Coding fonts", "Fira Code, Hack and the Nerd Fonts icon glyphs.",
         ["font-firacode", "font-hack-ttf", "nerd-fonts-ttf"]),
        ("Font Awesome", "Icon font used by bars like Waybar and polybar.", ["font-awesome6"]),
        ("Terminus", "Bitmap font for the console.", ["terminus-font"]),
    ])
    grid_section("Theme tools", "", [
        ("nwg-look", "Change GTK settings on Wayland compositors.", ["nwg-look"]),
        ("LXAppearance", "Change GTK settings on X11 window managers.", ["lxappearance"]),
        ("Qt theming", "qt5ct, qt6ct and Kvantum to theme Qt apps outside KDE.", ["qt5ct", "qt6ct", "kvantum"]),
    ])

    asec = ui.section(box, "Apply for " + fn.sudo_username,
                      "Writes ~/.config/gtk-3.0 and gtk-4.0 settings.ini and the default cursor. Used by window "
                      "managers and Wayland compositors; full desktops (Xfce, GNOME, Plasma) keep their own "
                      "appearance settings.")
    theme_combo = ui.dropdown(["…"])
    icon_combo = ui.dropdown(["…"])
    cursor_combo = ui.dropdown(["…"])
    dark = Gtk.Switch()
    asec.append(ui.row("GTK theme", "", theme_combo))
    asec.append(ui.row("Icons", "", icon_combo))
    asec.append(ui.row("Cursor", "", cursor_combo))
    asec.append(ui.row("Prefer dark", "", dark))
    apply_btn = ui.button("Apply", lambda: apply(), css="suggested-action")
    apply_btn.set_halign(Gtk.Align.END)
    asec.append(apply_btn)

    def apply():
        try:
            apply_gtk_settings(ui.dropdown_value(theme_combo), ui.dropdown_value(icon_combo),
                               ui.dropdown_value(cursor_combo), dark.get_active())
            win.notify("Appearance saved — restart apps to see it")
        except OSError as err:
            ui.message(win, "Could not write settings", str(err))

    fsec = ui.section(box, "Font rendering", "fontconfig presets linked into /etc/fonts/conf.d, then "
                                             "fontconfig is reconfigured.")
    switches = {}
    for conf, title, desc in FONT_OPTIONS:
        switch = Gtk.Switch()
        fsec.append(ui.row(title, desc, switch))
        switches[conf] = switch
    fbtn = ui.button("Apply font rendering", lambda: apply_fonts(), css="suggested-action")
    fbtn.set_halign(Gtk.Align.END)
    fsec.append(fbtn)

    def apply_fonts():
        lines = []
        for conf, switch in switches.items():
            if switch.get_active():
                lines.append(f"[ -e {FONTCONF_AVAIL}/{conf} ] && ln -sf {FONTCONF_AVAIL}/{conf} {FONTCONF_D}/ || "
                             f"echo 'missing {conf}'")
            else:
                lines.append(f"rm -f {FONTCONF_D}/{conf}")
        runner.run_task(win, "Font rendering", [("Link fontconfig presets", lines),
                                                ("Reconfigure fontconfig", ["xbps-reconfigure -f fontconfig"])],
                        on_done=lambda ok: refresh())

    gsec = ui.section(box, "Boot menu theme (GRUB)",
                      "Downloads the theme from its repository into /boot/grub/themes, sets GRUB_THEME in "
                      "/etc/default/grub and runs update-grub.")
    grub_current = ui.label("", css="vtt-mono vtt-dim", wrap=True)
    gsec.append(ui.row("Current theme", "", grub_current))
    grub_combo = ui.dropdown([t[0] for t in GRUB_THEMES])
    grub_license = ui.label("", css="vtt-dim", wrap=True)
    gsec.append(ui.row("Theme", "", grub_combo))
    gsec.append(grub_license)
    gbuttons = ui.hbox(ui.button("Plain menu", lambda: runner.run_task(
        win, "Plain GRUB menu", grub_themes.disable_steps(), on_done=lambda ok: refresh())),
        ui.button("Install and use", lambda: install_grub(), css="suggested-action"))
    gbuttons.set_halign(Gtk.Align.END)
    gsec.append(gbuttons)

    def show_grub_license(*_args):
        entry = GRUB_THEMES[grub_combo.get_selected()]
        grub_license.set_text(f"{entry[1]}  ·  License: {entry[4]}")
    grub_combo.connect("notify::selected", show_grub_license)
    show_grub_license()

    def install_grub():
        if not fn.is_installed("grub") and not fn.read_file(grub_themes.GRUB_DEFAULT):
            ui.message(win, "GRUB not found", "This system does not seem to boot with GRUB.")
            return
        title = ui.dropdown_value(grub_combo)
        runner.run_task(win, f"GRUB theme: {title}", grub_themes.install_steps(title), on_done=lambda ok: refresh())

    def read_current():
        values = {}
        path = gtk_settings_path("3")
        for key in ("gtk-theme-name", "gtk-icon-theme-name", "gtk-cursor-theme-name",
                    "gtk-application-prefer-dark-theme"):
            values[key] = fn.ini_get(path, "Settings", key)
        return values

    def refresh():
        fn.invalidate_pkg_cache()
        for card in cards:
            card.refresh()
        current = read_current()
        icons, cursors = installed_icons()
        ui.dropdown_set_items(theme_combo, installed_themes(), current.get("gtk-theme-name"))
        ui.dropdown_set_items(icon_combo, icons, current.get("gtk-icon-theme-name"))
        ui.dropdown_set_items(cursor_combo, cursors, current.get("gtk-cursor-theme-name"))
        dark.set_active((current.get("gtk-application-prefer-dark-theme") or "").lower() in ("true", "1"))
        grub_current.set_text(grub_themes.current_theme() or "none (plain menu)")
        for conf, switch in switches.items():
            switch.set_active(os.path.lexists(fn.p(f"{FONTCONF_D}/{conf}")))

    outer.vtt_refresh = refresh
    refresh()
    return outer
