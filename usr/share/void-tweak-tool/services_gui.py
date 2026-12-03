# ============================================================
# Void Linux Tweak Tool - Services page
# ============================================================
"""runit services: quick setups and the full /etc/sv list."""

from gi.repository import GLib, Gtk

import functions as fn
import runner
import services
import ui


def build(win):
    """Build the Services page."""
    outer, box = ui.page(
        "Services",
        "Void uses runit. A service is enabled by linking /etc/sv/<name> into "
        f"{fn.runsvdir()}; runit starts it within a few seconds and at every boot.")

    notebook = Gtk.Notebook()
    notebook.set_vexpand(True)
    box.append(notebook)

    # ── Quick setup tab ──
    quick = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    quick.set_margin_top(12)
    grid = ui.flow()
    quick.append(grid)
    cards = []
    for setup in services.quick_setups():
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("vtt-card")
        status = ui.pill()
        top = ui.hbox(ui.label(f"<b>{GLib.markup_escape_text(setup['title'])}</b>", markup=True,
                               css="vtt-card-title"), status)
        top.get_first_child().set_hexpand(True)
        card.append(top)
        card.append(ui.label(setup["description"], css="vtt-dim", wrap=True))
        facts = "packages: " + " ".join(setup["packages"])
        if setup["services"]:
            facts += "\nservices: " + " ".join(setup["services"])
        if setup["groups"]:
            facts += f"\ngroups for {setup['user']}: " + " ".join(setup["groups"])
        card.append(ui.label(facts, css="vtt-mono vtt-dim", wrap=True))
        btn = ui.button("Set up", css="suggested-action")
        btn.set_halign(Gtk.Align.END)
        btn.set_vexpand(True)
        btn.set_valign(Gtk.Align.END)
        btn.connect("clicked", lambda *_a, s=setup: runner.run_task(
            win, f"Set up {s['title']}", services.setup_steps(s), on_done=lambda ok: refresh()))
        card.append(btn)
        grid.append(card)
        cards.append((setup, status))
    notebook.append_page(quick, Gtk.Label(label="Quick setup"))

    # ── All services tab ──
    allbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    allbox.set_margin_top(12)
    search = Gtk.SearchEntry()
    search.set_placeholder_text("Filter services")
    allbox.append(search)
    listbox = Gtk.ListBox()
    listbox.add_css_class("boxed-list")
    listbox.set_selection_mode(Gtk.SelectionMode.NONE)
    listbox.set_filter_func(lambda row: search.get_text().lower() in row.vtt_name.lower())
    search.connect("search-changed", lambda *_: listbox.invalidate_filter())
    allbox.append(listbox)
    notebook.append_page(allbox, Gtk.Label(label="All services"))

    def make_row(name, enabled, state, detail):
        row = Gtk.ListBoxRow()
        row.vtt_name = name
        line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        for side in ("top", "bottom", "start", "end"):
            getattr(line, f"set_margin_{side}")(6)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        text.set_hexpand(True)
        text.append(ui.label(f"<b>{GLib.markup_escape_text(name)}</b>", markup=True))
        sub = services.DESCRIPTIONS.get(name, "")
        if name.startswith("agetty-"):
            sub = f"Login prompt on {name[7:]}"
        if detail:
            sub = f"{sub} · {detail}" if sub else detail
        if sub:
            text.append(ui.label(sub, css="vtt-dim"))
        line.append(text)
        kind = {"run": "ok", "down": "warn", "finish": "warn", "fail": "bad"}.get(state, "off")
        line.append(ui.pill({"off": "disabled"}.get(state, state), kind))
        for action, icon, tip in (("restart", "view-refresh-symbolic", "Restart"),
                                  ("down", "media-playback-stop-symbolic", "Stop until next boot"),
                                  ("up", "media-playback-start-symbolic", "Start")):
            btn = Gtk.Button(icon_name=icon)
            btn.set_tooltip_text(tip)
            btn.set_valign(Gtk.Align.CENTER)
            btn.set_sensitive(enabled)
            btn.connect("clicked", lambda *_a, a=action, n=name: control(a, n))
            line.append(btn)
        switch = Gtk.Switch()
        switch.set_active(enabled)
        switch.set_valign(Gtk.Align.CENTER)
        switch.set_tooltip_text("Enabled at boot (and started now)")
        switch.connect("state-set", lambda sw, value, n=name: toggle(sw, value, n))
        line.append(switch)
        row.set_child(line)
        return row

    def control(action, name):
        if not fn.is_root():
            ui.message(win, "Root required", f"sv {action} {name} needs root.")
            return
        if action == "down" and name in services.CRITICAL:
            ui.confirm(win, f"Stop {name}?",
                       f"{name} is important for a running desktop. Stopping it can end your session "
                       "or cut the network.", lambda: _do_control(action, name), destructive=True,
                       yes_label="Stop")
            return
        _do_control(action, name)

    def _do_control(action, name):
        ok, out = fn.sv_control(action, name)
        win.notify(out or f"sv {action} {name}")
        GLib.timeout_add(800, lambda: (refresh_list(), False)[1])

    def toggle(switch, value, name):
        if value == fn.service_enabled(name):
            return False
        if not fn.is_root():
            ui.message(win, "Root required", "Enabling or disabling services needs root.")
            return True  # True blocks the switch from changing state
        if not value and name in services.CRITICAL:
            ui.confirm(win, f"Disable {name}?",
                       f"Disabling {name} stops it immediately. {name} is important for a running "
                       "desktop: your session may end or the network may drop.",
                       lambda: _apply_toggle(name, False), destructive=True, yes_label="Disable")
            return True
        _apply_toggle(name, value)
        return False

    def _apply_toggle(name, value):
        ok, msg = fn.enable_service_now(name) if value else fn.disable_service_now(name)
        win.notify(msg)
        GLib.timeout_add(1500, lambda: (refresh_list(), False)[1])

    def refresh_list():
        ui.async_call(services.all_service_rows, fill_list)

    def fill_list(rows):
        child = listbox.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            listbox.remove(child)
            child = nxt
        if not rows:
            listbox.append(ui.label("No services found in /etc/sv.", css="vtt-dim"))
        for data in rows or []:
            listbox.append(make_row(*data))

    def refresh():
        fn.invalidate_pkg_cache()
        for setup, status in cards:
            kind, text = services.setup_state(setup)
            ui.set_pill(status, text, kind)
        refresh_list()

    outer.vtt_refresh = refresh
    refresh()
    return outer
