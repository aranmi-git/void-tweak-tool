# ============================================================
# Void Linux Tweak Tool - Display manager page
# ============================================================
"""Choose the login screen and set up autologin."""

from gi.repository import Gtk

import display_manager as dm
import functions as fn
import runner
import ui


def build(win):
    """Build the Display manager page."""
    outer, box = ui.page(
        "Display manager",
        "The graphical login screen. Only one should be enabled. Switching takes effect after a reboot, "
        "so your current session is never cut off.")

    pending = ui.label("", css="vtt-dim", wrap=True)
    box.append(pending)
    sec = ui.section(box, "Login screens")
    rows = {}
    for service, (title, packages, desc) in dm.DMS.items():
        status = ui.pill()
        use = ui.button("Make default", lambda s=service: make_default(s), css="suggested-action")
        off = ui.button("Disable", lambda s=service: disable(s))
        sec.append(ui.row(title, f"{desc}\npackages: {' '.join(packages)}", status, use, off))
        rows[service] = (status, use, off)

    asec = ui.section(box, "Autologin", "Log in without typing a password. Works with SDDM, LightDM and GDM.")
    users = fn.list_human_users() or [fn.sudo_username]
    user_combo = ui.dropdown(users, fn.sudo_username)
    session_combo = ui.dropdown(["(no sessions)"])
    dm_combo = ui.dropdown(["sddm", "lightdm", "gdm"])
    asec.append(ui.row("Display manager", "", dm_combo))
    asec.append(ui.row("User", "", user_combo))
    asec.append(ui.row("Session", "Desktop session started automatically.", session_combo))
    autologin_state = ui.label("", css="vtt-dim")
    asec.append(autologin_state)
    abuttons = ui.hbox(ui.button("Disable autologin", lambda: autologin(False)),
                       ui.button("Enable autologin", lambda: autologin(True), css="suggested-action"))
    abuttons.set_halign(Gtk.Align.END)
    asec.append(abuttons)
    dm_combo.connect("notify::selected", lambda *_: show_autologin())

    def make_default(service):
        runner.run_task(win, f"Use {dm.DMS[service][0]}", dm.set_default_steps(service),
                        on_done=lambda ok: refresh())

    def disable(service):
        runner.run_task(win, f"Disable {service}", dm.disable_steps(service), destructive=True,
                        message=f"Stop using {service}. You will get a text login on tty1 after reboot.",
                        on_done=lambda ok: refresh())

    def autologin(enable):
        service = ui.dropdown_value(dm_combo)
        if not fn.is_root():
            ui.message(win, "Root required", "Writing display manager configuration needs root.")
            return
        user = ui.dropdown_value(user_combo) if enable else None
        session = ui.dropdown_value(session_combo)
        if enable and (not session or session.startswith("(")):
            ui.message(win, "No session", "Install a desktop first; no session files were found.")
            return
        try:
            msg = dm.set_autologin(service, user, session)
        except OSError as err:
            msg = f"Failed: {err}"
            fn.log_error(msg)
        win.notify(msg)
        show_autologin()

    def show_autologin():
        service = ui.dropdown_value(dm_combo)
        user, session = dm.autologin_state(service)
        autologin_state.set_text(f"Current: {user} → {session or 'default session'}" if user
                                 else "Current: autologin is off")

    def refresh():
        fn.invalidate_pkg_cache()
        st = dm.states()
        for service, (status, use, off) in rows.items():
            installed, enabled, running = st[service]
            if running:
                ui.set_pill(status, "running", "ok")
            elif enabled:
                ui.set_pill(status, "enabled", "ok")
            elif installed:
                ui.set_pill(status, "installed", "warn")
            else:
                ui.set_pill(status, "not installed", "off")
            use.set_sensitive(not enabled)
            off.set_sensitive(enabled)
        queued = fn.pending_boot_actions()
        pending.set_text("A display manager change is queued for the next boot." if "display-manager" in queued
                         else "")
        ui.dropdown_set_items(session_combo, dm.sessions() or ["(no sessions)"])
        enabled_dm = next((s for s in ("sddm", "lightdm", "gdm") if st[s][1]), None)
        if enabled_dm:
            dm_combo.set_selected(["sddm", "lightdm", "gdm"].index(enabled_dm))
        show_autologin()

    outer.vtt_refresh = refresh
    refresh()
    return outer
