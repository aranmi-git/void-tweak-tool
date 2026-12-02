# ============================================================
# Void Linux Tweak Tool - Packages page
# ============================================================
"""Search, install, remove, hold, export and import packages."""

import os
import re

from gi.repository import GLib, Gtk

import functions as fn
import runner
import ui

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")


def build(win):
    """Build the Packages page."""
    outer, box = ui.page("Packages", "Search the Void repositories and manage what is installed.")

    # ── Search ──
    sec = ui.section(box, "Search")
    search = Gtk.SearchEntry()
    search.set_placeholder_text("Package name or description, then Enter")
    search.set_hexpand(True)
    sec.append(ui.hbox(search, ui.button("Search", lambda: do_search())))
    info = ui.label("", css="vtt-dim")
    sec.append(info)
    results = Gtk.ListBox()
    results.set_selection_mode(Gtk.SelectionMode.NONE)
    results.add_css_class("boxed-list")
    scrolled = Gtk.ScrolledWindow()
    scrolled.set_min_content_height(320)
    scrolled.set_child(results)
    sec.append(scrolled)
    actions = ui.hbox(ui.button("Remove selected", lambda: act(False)),
                      ui.button("Install selected", lambda: act(True), css="suggested-action"))
    actions.set_halign(Gtk.Align.END)
    sec.append(actions)
    checks = {}

    def do_search():
        term = search.get_text().strip()
        if len(term) < 2:
            info.set_text("Type at least two characters.")
            return
        info.set_text("Searching…")
        ui.async_call(fn.repo_search, show_results, term)

    def show_results(found):
        checks.clear()
        child = results.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            results.remove(child)
            child = nxt
        found = found or []
        term = search.get_text().strip().lower()
        # exact and prefix matches first
        found.sort(key=lambda r: (r[1].lower() != term, not r[1].lower().startswith(term), r[1]))
        info.set_text(f"{len(found)} packages" + (" (showing 300)" if len(found) > 300 else "")
                      if found else "Nothing found. Sync the repositories if this is a fresh install.")
        for installed, name, ver, desc in found[:300]:
            line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            for side in ("top", "bottom", "start", "end"):
                getattr(line, f"set_margin_{side}")(4)
            check = Gtk.CheckButton()
            checks[name] = check
            line.append(check)
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            text.set_hexpand(True)
            text.append(ui.label(f"<b>{GLib.markup_escape_text(name)}</b>  {GLib.markup_escape_text(ver)}",
                                 markup=True))
            text.append(ui.label(desc, css="vtt-dim", wrap=True))
            line.append(text)
            if installed:
                line.append(ui.pill("installed", "ok"))
            results.append(line)

    search.connect("activate", lambda *_: do_search())

    def act(install):
        names = [n for n, c in checks.items() if c.get_active()]
        if not names:
            win.notify("Tick one or more packages first")
            return
        if install:
            runner.run_task(win, "Install packages", [(f"Install {' '.join(names)}", [fn.xi(names)])],
                            on_done=lambda ok: do_search())
        else:
            names = [n for n in names if fn.is_installed(n)]
            if not names:
                win.notify("None of the selected packages are installed")
                return
            runner.run_task(win, "Remove packages", [(f"Remove {' '.join(names)}", [fn.xr(names)])],
                            destructive=True, on_done=lambda ok: do_search())

    # ── Installed by you ──
    msec = ui.section(box, "Your package list",
                      "Packages you installed yourself (not pulled in as dependencies). Export the list to "
                      "rebuild the same setup on another Void machine.")
    count = ui.label("", css="vtt-dim")
    export_path = os.path.join(fn.home, "void-packages.txt")
    msec.append(ui.row("Manually installed", "", count,
                       ui.button("Show", lambda: ui.async_call(fn.manual_packages, lambda items: ui.show_text(
                           win, "Manually installed packages", "\n".join(items or []))))))
    msec.append(ui.row("Export", f"Writes {export_path}", ui.button("Export", lambda: export())))
    msec.append(ui.row("Import", "Install every package listed in a file (one name per line).",
                       ui.button("Import…", lambda: ui.ask_text(win, "Import package list", "File to read:",
                                                                lambda path: import_list(path),
                                                                initial=export_path))))

    def export():
        items = fn.manual_packages()
        if not items:
            ui.message(win, "Nothing to export", "xbps-query -m returned no packages.")
            return
        try:
            with open(export_path, "w", encoding="utf-8") as handle:
                handle.write("\n".join(items) + "\n")
            fn.chown_to_user(export_path)
            fn.log_success(f"exported {len(items)} packages to {export_path}")
            win.notify(f"Exported {len(items)} packages to {export_path}")
        except OSError as err:
            ui.message(win, "Export failed", str(err))

    def import_list(path):
        try:
            with open(os.path.expanduser(path), encoding="utf-8") as handle:
                names = [x.split("#")[0].strip() for x in handle]
        except OSError as err:
            ui.message(win, "Cannot read file", str(err))
            return
        names = [n for n in names if n and NAME_RE.match(n)]
        missing = [n for n in names if not fn.is_installed(n)]
        if not missing:
            ui.message(win, "Nothing to do", "Every package in the list is already installed.")
            return
        runner.run_task(win, "Import package list", [(f"Install {len(missing)} packages", [fn.xi(missing)])],
                        message=f"Install {len(missing)} packages from {path}:\n\n" + " ".join(missing))

    # ── Holds ──
    hsec = ui.section(box, "Held packages", "A held package is never updated until you release it "
                                            "(xbps-pkgdb -m hold).")
    holds = ui.label("", css="vtt-mono", wrap=True)
    hsec.append(holds)
    hbuttons = ui.hbox(ui.button("Release…", lambda: ask_hold(False)), ui.button("Hold…", lambda: ask_hold(True)))
    hbuttons.set_halign(Gtk.Align.END)
    hsec.append(hbuttons)

    def ask_hold(hold):
        ui.ask_text(win, "Hold package" if hold else "Release package", "Package name:",
                    lambda name: set_hold(name, hold))

    def set_hold(name, hold):
        if not fn.is_root():
            ui.message(win, "Root required", "Holding packages needs root.")
            return
        if not fn.is_installed(name):
            ui.message(win, "Not installed", f"{name} is not installed.")
            return
        rc, out = fn.run(["xbps-pkgdb", "-m", "hold" if hold else "unhold", name])
        (fn.log_success if rc == 0 else fn.log_error)(f"{'hold' if hold else 'unhold'} {name}: {out.strip()}")
        win.notify(f"{name} {'held' if hold else 'released'}" if rc == 0 else f"Failed: {out.strip()}")
        refresh()

    def refresh():
        def collect():
            return len(fn.manual_packages()), fn.held_packages()

        def show(data):
            if not data:
                return
            n, held = data
            count.set_text(f"{n} packages")
            holds.set_text(", ".join(held) if held else "No packages on hold.")
        ui.async_call(collect, show)

    outer.vtt_refresh = refresh
    refresh()
    return outer
