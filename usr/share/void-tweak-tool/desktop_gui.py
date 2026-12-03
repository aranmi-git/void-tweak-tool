# ============================================================
# Void Linux Tweak Tool - Desktop page
# ============================================================
"""Install and remove desktop environments, window managers and Wayland compositors, and manage the
entries the login screen shows."""

from gi.repository import Gtk

import desktop_data
import functions as fn
import runner
import sessions
import ui

VOID_SESSION_NOTE = (
    "Entries named \"… (Void session)\" come from void-install.sh: they start the desktop through "
    "/usr/local/bin/void-session, which adds a D-Bus session and PipeWire. Those are the ones to pick for window "
    "managers (Sway, i3, bspwm, niri, river…). The plain entries with the same name come from the packages and "
    "start the program bare, which is why Sway can end up on a blank screen with only a cursor.")


def build(win):
    """Build the Desktop page."""
    outer, box = ui.page(
        "Desktop",
        "Install or remove a desktop environment, window manager or Wayland compositor, and tidy the list of "
        "sessions on the login screen. Session basics (dbus, elogind, polkit) are installed and enabled with it.")

    state = {"entries": [], "installed": [], "running": set()}

    # ── Installed desktops ──
    inst_sec = ui.section(box, "Installed desktops & window managers",
                          "Remove takes away the desktop's own packages and its login entries. Programs another "
                          "installed desktop also uses, and the shared X11/Wayland basics, are kept.")
    inst_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    inst_sec.append(inst_list)

    # ── Login screen entries ──
    ent_sec = ui.section(box, "Login screen entries",
                         "Everything your display manager offers, from /usr/share/xsessions and "
                         "/usr/share/wayland-sessions. Removing an entry keeps a backup, so you can restore it "
                         "below. Entries a package installed stay hidden after updates too.")
    ent_sec.append(ui.label(VOID_SESSION_NOTE, css="vtt-dim", wrap=True))
    broken_bar = ui.hbox()
    ent_sec.append(broken_bar)
    ent_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    ent_sec.append(ent_list)

    hid_sec = ui.section(box, "Removed entries", "Entries you removed. Restore puts them back on the login screen.")
    hid_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    hid_sec.append(hid_list)

    def clear(container):
        child = container.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            container.remove(child)
            child = nxt

    def done(_ok=None):
        refresh()

    def remove_desktop(desktop_id):
        title = desktop_data.entry(desktop_id)[1]
        if desktop_id in sessions.running_desktops():
            ui.message(win, f"{title} is running",
                       f"You are using {title} right now. Log in to another desktop first, then remove it.")
            return
        steps = sessions.remove_desktop_steps(desktop_id, state["entries"] or None)
        packages = sessions.removal_packages(desktop_id)
        kept = [x for x in desktop_data.own_packages(desktop_id) if fn.is_installed(x) and x not in packages]
        text = f"Packages removed (with dependencies nothing else needs): {' '.join(packages) or 'none'}."
        if kept:
            text += f"\nKept because another installed desktop uses them: {' '.join(kept)}."
        runner.run_task(win, f"Remove {title}", steps, on_done=done, message=text, destructive=True)

    def remove_entries(items, title):
        steps = [(f"Remove {item['name']}", sessions.hide_lines(item)) for item in items]
        text = "\n".join(f"• {item['name']} ({item['file']}, {sessions.origin(item)})" for item in items)
        runner.run_task(win, title, steps, on_done=done, message=text, destructive=True)

    def restore_entry(kind, name):
        runner.run_task(win, f"Restore {name}", [(f"Restore {name}", sessions.restore_lines(kind, name))],
                        on_done=done)

    def load():
        installed = sessions.installed_desktops()
        return {"entries": sessions.entries(), "installed": installed, "running": sessions.running_desktops(),
                "hidden": sessions.hidden(),
                "removal": {d: sessions.removal_packages(d, installed) for d in installed}}

    def fill(data):
        if not data:
            return
        state.update(data)
        clear(inst_list)
        if not data["installed"]:
            inst_list.append(ui.label("None of the desktops below is installed.", css="vtt-dim"))
        for desktop_id in data["installed"]:
            title = desktop_data.entry(desktop_id)[1]
            kind = desktop_data.entry(desktop_id)[2]
            running = desktop_id in data["running"]
            button = ui.button("Remove", lambda d=desktop_id: remove_desktop(d), css="destructive-action")
            button.set_sensitive(not running)
            pkgs = data["removal"].get(desktop_id) or []
            sub = f"{kind} · removes: {' '.join(pkgs) or 'nothing (all shared)'}"
            inst_list.append(ui.row(title, sub, ui.pill("running now", "ok") if running else None, button))

        clear(ent_list)
        clear(broken_bar)
        entries = data["entries"]
        if not entries:
            ent_list.append(ui.label("No session entries found.", css="vtt-dim"))
        broken = [e for e in entries if e["broken"]]
        if broken:
            broken_bar.append(ui.label(f"{len(broken)} entr{'y starts' if len(broken) == 1 else 'ies start'} a "
                                       "program that is not installed.", css="vtt-dim"))
            broken_bar.append(ui.button("Remove broken entries",
                                        lambda: remove_entries(broken, "Remove broken login entries")))
        for item in entries:
            sub = f"{item['kind']} · {sessions.origin(item)} · {item['file']}"
            pills = []
            if item["broken"]:
                pills.append(ui.pill("program missing", "bad"))
            elif item["custom"]:
                pills.append(ui.pill("recommended", "ok"))
            if item["desktop"] in data["running"]:
                pills.append(ui.pill("in use", "warn"))
            button = ui.button("Remove", lambda i=item: remove_entries([i], f"Remove {i['name']}"))
            ent_list.append(ui.row(item["name"], sub, *pills, button))

        clear(hid_list)
        if not data["hidden"]:
            hid_list.append(ui.label("Nothing removed.", css="vtt-dim"))
        for kind, name in data["hidden"]:
            hid_list.append(ui.row(name[:-8], f"was in /usr/share/{kind}",
                                   ui.button("Restore", lambda k=kind, n=name: restore_entry(k, n))))
        for card in cards:
            card.refresh()

    # ── Install cards ──
    cards = []
    for kind in ["Full desktop", "X11 window manager", "Wayland compositor"]:
        ksec = ui.section(box, kind + "s")
        grid = ui.flow()
        ksec.append(grid)
        for desktop_id, title, dkind, desc, packages, dm in desktop_data.DESKTOPS:
            if dkind != kind:
                continue
            pkgs = list(dict.fromkeys(packages + desktop_data.SESSION_BASE))
            card = ui.PackageCard(
                win, title, f"{desc}\nSuggested display manager: {dm}.", pkgs,
                post_install=desktop_data.post_install_lines(),
                remove_packages=[desktop_data.main_package(desktop_id)] + desktop_data.ALT_MAIN.get(desktop_id, []),
                on_remove=lambda d=desktop_id: remove_desktop(d))
            grid.append(card.widget)
            cards.append(card)

    def refresh():
        fn.invalidate_pkg_cache()
        ui.async_call(load, fill)

    ui.async_call(load, fill)
    outer.vtt_refresh = refresh
    return outer
