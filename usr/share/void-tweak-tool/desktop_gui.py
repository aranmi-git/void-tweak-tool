# ============================================================
# Void Linux Tweak Tool - Desktop page
# ============================================================
"""Install desktop environments, window managers and Wayland compositors."""

import glob
import os

import desktop_data
import functions as fn
import ui


def installed_sessions():
    """Session names from /usr/share/xsessions and wayland-sessions."""
    names = []
    for kind in ("xsessions", "wayland-sessions"):
        for path in sorted(glob.glob(fn.p(f"/usr/share/{kind}/*.desktop"))):
            title = os.path.basename(path)[:-8]
            try:
                with open(path, encoding="utf-8", errors="replace") as handle:
                    for line in handle:
                        if line.startswith("Name="):
                            title = line[5:].strip()
                            break
            except OSError:
                pass
            names.append(f"{title} ({'Wayland' if kind.startswith('wayland') else 'X11'})")
    return names


def build(win):
    """Build the Desktop page."""
    outer, box = ui.page(
        "Desktop",
        "Install a desktop environment, window manager or Wayland compositor. Session basics (dbus, elogind, "
        "polkit) are installed and enabled with it. You can have several installed side by side.")
    sessions = installed_sessions()
    sec = ui.section(box, "Installed sessions")
    sec.append(ui.label(", ".join(sessions) if sessions else "No graphical sessions installed yet.", wrap=True))

    cards = []
    kinds = ["Full desktop", "X11 window manager", "Wayland compositor"]
    for kind in kinds:
        ksec = ui.section(box, kind + "s")
        grid = ui.flow()
        ksec.append(grid)
        for _id, title, dkind, desc, packages, dm in desktop_data.DESKTOPS:
            if dkind != kind:
                continue
            pkgs = list(dict.fromkeys(packages + desktop_data.SESSION_BASE))
            card = ui.PackageCard(
                win, title, f"{desc}\nSuggested display manager: {dm}.", pkgs,
                post_install=desktop_data.post_install_lines(),
                remove_packages=[p for p in packages if p not in desktop_data.X11_BASE
                                 and p not in desktop_data.WAYLAND_BASE])
            grid.append(card.widget)
            cards.append(card)

    def refresh():
        fn.invalidate_pkg_cache()
        for card in cards:
            card.refresh()

    outer.vtt_refresh = refresh
    return outer
