# ============================================================
# Void Linux Tweak Tool - Repositories page
# ============================================================
"""Optional repositories, mirrors and ignored packages."""

from gi.repository import Gtk

import functions as fn
import repos
import runner
import ui


def build(win):
    """Build the Repositories page."""
    outer, box = ui.page("Repositories", "Choose which Void repositories are enabled and which mirror xbps uses.")

    # ── Optional repositories ──
    sec = ui.section(box, "Optional repositories",
                     "Each repository is enabled by installing its void-repo-* package. "
                     "The first sync asks xbps to import the repository's signing key.")
    repo_rows = []
    for package, title, desc, glibc_only in repos.OPTIONAL_REPOS:
        switch = Gtk.Switch()
        status = ui.pill()
        if glibc_only and not fn.is_x86_64_glibc():
            switch.set_sensitive(False)
            desc += "  (Only available on x86_64 glibc.)"
        sec.append(ui.row(title, desc, status, switch))
        repo_rows.append((package, title, switch, status))

    def toggle(switch, _param, package):
        if getattr(switch, "vtt_updating", False):
            return
        enable = switch.get_active()
        if enable == fn.is_installed(package):
            return
        runner.run_task(win, ("Enable " if enable else "Disable ") + package,
                        repos.repo_toggle_steps(package, enable),
                        on_done=lambda ok: refresh(), destructive=not enable)
        refresh_switches()  # the switch follows the real state, not the click

    for package, _title, switch, _status in repo_rows:
        switch.connect("notify::active", toggle, package)

    def refresh_switches():
        for package, _title, switch, status in repo_rows:
            on = fn.is_installed(package)
            switch.vtt_updating = True
            switch.set_active(on)
            switch.vtt_updating = False
            ui.set_pill(status, "enabled" if on else "disabled", "ok" if on else "off")

    # ── Mirror ──
    msec = ui.section(box, "Mirror",
                      "Pick a mirror close to you. Tier 1 mirrors are run by the Void project; "
                      "tier 2 mirrors are run by others. The list comes from xmirror.")
    current = ui.label("", css="vtt-mono", selectable=True)
    msec.append(ui.row("Current mirror", "", current))
    mirrors = repos.load_mirrors()
    labels = [repos.mirror_label(m) for m in mirrors]
    combo = ui.dropdown(labels)
    combo.set_hexpand(True)
    msec.append(combo)
    speed_label = ui.label("", css="vtt-dim vtt-mono", wrap=True)

    def apply_mirror():
        index = combo.get_selected()
        if index >= len(mirrors):
            return
        base = mirrors[index]["url"]
        runner.run_task(win, "Change mirror", repos.set_mirror_steps(base),
                        message=f"All official repository files will point to:\n\n{base}\n\n"
                                "Previous files in /etc/xbps.d are backed up first.",
                        on_done=lambda ok: refresh())

    def reset_mirror():
        runner.run_task(win, "Reset mirror", repos.reset_mirror_steps(),
                        message=f"Remove the overrides in /etc/xbps.d so {repos.DEFAULT_MIRROR} is used again.",
                        on_done=lambda ok: refresh())

    def speed_test():
        speed_label.set_text("Testing… (one request per mirror)")
        test_button.set_sensitive(False)

        def work():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                times = list(pool.map(lambda m: repos.measure(m["url"]), mirrors))
            return times

        def done(times):
            test_button.set_sensitive(True)
            if not times:
                return
            ranked = sorted(zip(times, mirrors, strict=False), key=lambda x: (x[0] is None, x[0] or 0))
            lines = [f"{(f'{t * 1000:5.0f} ms' if t is not None else ' unreachable')}  {m['url']}"
                     for t, m in ranked[:8]]
            speed_label.set_text("Fastest from here:\n" + "\n".join(lines))
            if ranked and ranked[0][0] is not None:
                combo.set_selected(mirrors.index(ranked[0][1]))
            fn.log_info("mirror test: " + "; ".join(lines[:3]))
        ui.async_call(work, done)

    test_button = ui.button("Test speed", speed_test)
    buttons = ui.hbox(test_button, ui.button("Reset to default", reset_mirror),
                      ui.button("Use this mirror", apply_mirror, css="suggested-action"))
    buttons.set_halign(Gtk.Align.END)
    msec.append(buttons)
    msec.append(speed_label)
    if fn.which("xmirror"):
        msec.append(ui.row("xmirror", "The official interactive mirror picker.",
                           ui.button("Open xmirror", lambda: runner.open_in_terminal(win, "xmirror"))))

    # ── Ignored packages ──
    isec = ui.section(box, "Ignored packages (ignorepkg)",
                      "xbps treats an ignored package as already present, so it is never pulled in as a "
                      "dependency. Typical use: replace sudo with opendoas, or keep a desktop meta package "
                      "from reinstalling an app you removed.")
    ignore_label = ui.label("", css="vtt-mono", wrap=True)
    isec.append(ignore_label)

    def add_ignore():
        ui.ask_text(win, "Ignore package", "Package name to ignore:", lambda name: change_ignore(name, True),
                    placeholder="e.g. sudo")

    def remove_ignore():
        current_list = repos.ignored_packages()
        if not current_list:
            return
        ui.ask_text(win, "Stop ignoring", "Package name to stop ignoring:\n" + ", ".join(current_list),
                    lambda name: change_ignore(name, False))

    def change_ignore(name, add):
        if not fn.is_root():
            ui.message(win, "Root required", "Changing /etc/xbps.d needs root.")
            return
        items = repos.ignored_packages()
        if add and name not in items:
            items.append(name)
        elif not add and name in items:
            items.remove(name)
        repos.save_ignored(items)
        win.notify(f"{'Ignoring' if add else 'No longer ignoring'} {name}")
        refresh()

    ibuttons = ui.hbox(ui.button("Add…", add_ignore), ui.button("Remove…", remove_ignore))
    ibuttons.set_halign(Gtk.Align.END)
    isec.append(ibuttons)

    # ── Configured list ──
    lsec = ui.section(box, "Configured repositories")
    repo_list = ui.label("", css="vtt-mono", selectable=True, wrap=True)
    lsec.append(repo_list)

    def refresh():
        fn.invalidate_pkg_cache()
        refresh_switches()
        cur = repos.current_mirror()
        current.set_text(cur)
        for index, mirror in enumerate(mirrors):
            if mirror["url"] == cur:
                combo.set_selected(index)
        ign = repos.ignored_packages()
        ignore_label.set_text(", ".join(ign) if ign else "No packages ignored.")
        repo_list.set_text("\n".join(fn.configured_repositories()) or "none found")

    outer.vtt_refresh = refresh
    refresh()
    return outer
