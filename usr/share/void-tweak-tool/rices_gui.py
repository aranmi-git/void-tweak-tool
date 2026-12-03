# ============================================================
# Void Linux Tweak Tool - Rices page
# ============================================================
"""The most popular community setups for every desktop and window manager in VTT."""

from gi.repository import GLib, Gtk

import functions as fn
import rices
import runner
import ui
from rices_data import GENERATED, RICES, TARGETS, VOID_INSTALLERS


def build(win):
    """Build the Rices page."""
    outer, box = ui.page(
        "Rices",
        "The five most-starred GitHub setups for each desktop and window manager, updated within the past "
        f"year (list made {GENERATED}). Installing downloads the rice, installs the Void packages its configs "
        "need, and copies the configs into your home. Everything replaced is backed up and can be restored.")
    box.append(ui.label("Rices are other people's personal setups: expect to adjust monitors, fonts and key "
                        "bindings. Their own install scripts are not run, because they are written for Arch.",
                        css="vtt-dim", wrap=True))

    names = [t for t in TARGETS if RICES.get(t)]
    labels = [f"{TARGETS[t]['title']} ({len(RICES[t])})" for t in names]
    combo = ui.dropdown(labels)
    box.append(ui.row("Desktop / window manager", "", combo))
    holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    box.append(holder)
    empty = [TARGETS[t]["title"] for t in TARGETS if not RICES.get(t)]
    if empty:
        box.append(ui.label("No rice updated in the past year was found for: " + ", ".join(empty) + ".",
                            css="vtt-dim", wrap=True))

    def show():
        child = holder.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            holder.remove(child)
            child = nxt
        target = names[combo.get_selected()]
        for entry in RICES[target]:
            holder.append(card(target, entry))

    def card(target, entry):
        repo = entry["repo"]
        widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        widget.add_css_class("vtt-card")
        status = ui.pill()
        head = ui.hbox(ui.label(f"<b>{GLib.markup_escape_text(repo)}</b>", markup=True, css="vtt-card-title"),
                       ui.label(f"★ {entry['stars']:,}", css="vtt-dim"), status)
        head.get_first_child().set_hexpand(True)
        widget.append(head)
        if entry.get("description"):
            widget.append(ui.label(entry["description"], wrap=True))
        facts = f"License: {entry['license']} · last update {entry['pushed']}"
        if repo in VOID_INSTALLERS:
            facts += " · uses its own installer, which supports Void"
        if entry.get("also"):
            facts += " · also has configs for " + ", ".join(entry["also"])
        widget.append(ui.label(facts, css="vtt-dim", wrap=True))
        install = ui.button("Install", lambda: start_install(target, repo), css="suggested-action")
        restore = ui.button("Restore my files", lambda: restore_rice(repo))
        github = ui.button("Open on GitHub", lambda: open_url(f"https://github.com/{repo}"))
        buttons = ui.hbox(github, restore, install)
        buttons.set_halign(Gtk.Align.END)
        widget.append(buttons)
        installed = rices.is_installed(repo)
        label = "installed" if installed else ("downloaded" if rices.is_downloaded(repo) else "not installed")
        ui.set_pill(status, label, "ok" if installed else "off")
        restore.set_sensitive(installed)
        return widget

    def open_url(url):
        ui.open_link(win, url)

    def start_install(target, repo):
        if repo in VOID_INSTALLERS:
            command = VOID_INSTALLERS[repo]
            runner.run_task(
                win, f"Download {repo}", rices.download_steps(repo),
                message=f"Download {repo}, then open a terminal as {fn.sudo_username} that runs its own installer "
                        f"({command}). That installer supports Void Linux and asks for your password itself.",
                on_done=lambda ok: ok and runner.open_in_terminal_as_user(win, command, rices.repo_dir(repo)))
            return
        runner.run_task(win, f"Download {repo}", rices.download_steps(repo),
                        message=f"Download {repo} into ~/{rices.STORE}. Nothing is changed yet: you see exactly "
                                "what would be installed and copied before anything happens.",
                        on_done=lambda ok: ok and review(target, repo))

    def review(target, repo):
        win.notify("Checking the rice…")
        ui.async_call(lambda: rices.with_check(rices.plan(repo, target), target, repo),
                      lambda the_plan: the_plan and confirm_install(target, repo, the_plan))

    def confirm_install(target, repo, the_plan):
        import rice_check
        if not the_plan["copies"]:
            ui.message(win, "Nothing to install", "\n".join(the_plan["warnings"]))
            return
        check = the_plan["check"]
        kind, summary = rice_check.verdict(check)
        home_dir = fn.home
        lines = [f"  {dest.replace(home_dir, '~')}" for _src, dest in the_plan["copies"]]
        text = f"Compatibility: {summary}\n\n"
        if check["problems"]:
            text += "Will not work without your help:\n" + "\n".join(f"  ✗ {p}" for p in check["problems"]) + "\n\n"
        notes = check["notes"] + the_plan["warnings"]
        if notes:
            text += "Fixed or noted for Void:\n" + "\n".join(f"  • {n}" for n in notes) + "\n\n"
        text += (f"Packages: {' '.join(the_plan['packages']) or 'none'}\n\n"
                 f"Copied into your home ({len(lines)} items; anything already there is backed up first):\n"
                 + "\n".join(lines[:50]) + ("\n  …" if len(lines) > 50 else ""))
        steps = rices.install_steps(repo, the_plan)

        def done(ok):
            if ok and check["patches"]:
                changes = rice_check.apply_patches(check["patches"])
                fn.log_info(f"applied {len(changes)} Void fixes to {repo}")
            finished(target, ok)
        runner.run_task(win, f"Install {repo}", steps, message=text, on_done=done,
                        destructive=kind == "bad")

    def finished(target, ok):
        show()
        if ok:
            session = TARGETS[target]["title"]
            ui.message(win, "Rice installed",
                       f"Log out and choose {session} at the login screen. If there is a '{session} (Void session)' "
                       "entry, use that one: it starts the session with D-Bus and sound, which bars, tray icons "
                       "and notifications need.\n\n"
                       "Wallpapers that came with the rice are in ~/Pictures/Wallpapers and show up on the "
                       "Wallpapers page. To go back, use 'Restore my files'.")

    def restore_rice(repo):
        newer = rices.installed_after(repo)
        message = "Remove the rice's copied configs and move your previous files back."
        if newer:
            message += ("\n\nInstalled after this one: " + ", ".join(newer) + ". Restore those first, newest first, "
                        "or some of your original files will come back as that rice's copies.")
        runner.run_task(win, f"Restore files replaced by {repo}", rices.restore_steps(repo), destructive=True,
                        message=message, on_done=lambda ok: show())

    combo.connect("notify::selected", lambda *_: show())
    show()
    outer.vtt_refresh = show
    return outer
