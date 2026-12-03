# ============================================================
# Void Linux Tweak Tool - Dotfiles page
# ============================================================
"""Starter configs, colour themes and shell/terminal setups for your user."""

from gi.repository import GLib, Gtk

import dotfiles as df
import dotfiles_data as data
import functions as fn
import runner
import ui


def build(win):
    """Build the Dotfiles page."""
    user = fn.sudo_username
    outer, box = ui.page(
        "Dotfiles",
        f"Configuration files for {user}. Every file that already exists is backed up first as "
        "<file>.vtt-<date>.bak, and nothing is written outside your home folder.")

    # ── Starter configs ──
    ssec = ui.section(box, "Starter configs",
                      "Copies the default config that Void's package ships into ~/.config, so you have something "
                      "to edit. bspwm, river and herbstluftwm do nothing at all without one.")
    hook = Gtk.CheckButton(label="Add a line that loads the wallpaper you set on the Wallpapers page "
                                 "(window managers only)")
    hook.set_active(True)
    ssec.append(hook)
    starter_rows = {}
    for program in data.STARTERS:
        status = ui.pill()
        btn = ui.button("Copy", lambda p=program: copy_starter(p))
        files = ui.label("", css="vtt-dim vtt-mono", wrap=True)
        row = ui.row(program, "", status, btn)
        row.get_first_child().append(files)
        ssec.append(row)
        starter_rows[program] = (status, btn, files)

    def copy_starter(program):
        _inst, rows = df.starter_status(program)
        lines = [f"{src}  →  {dest}" + ("   (existing file is backed up)" if exists else "")
                 for src, dest, exists, _x in rows if src]

        def go():
            try:
                written = df.copy_starter(program, hook.get_active())
                win.notify(f"{program}: wrote {len(written)} file(s)")
            except OSError as err:
                ui.message(win, "Could not copy", str(err))
            refresh()
        ui.confirm(win, f"Copy {program} config", "These files will be written:\n\n" + "\n".join(lines), go,
                   yes_label="Copy")

    # ── Colour themes ──
    tsec = ui.section(box, "Colour themes",
                      "One scheme across your terminal and tools. Files come straight from each scheme's official "
                      "repository; your config only gets one line that loads them, so switching schemes later "
                      "replaces the theme and nothing else.")
    scheme_combo = ui.dropdown(list(data.SCHEMES))
    source_label = ui.label("", css="vtt-dim", wrap=True)
    tsec.append(ui.row("Scheme", "", scheme_combo))
    tsec.append(source_label)
    app_box = Gtk.FlowBox()
    app_box.set_selection_mode(Gtk.SelectionMode.NONE)
    app_box.set_max_children_per_line(4)
    app_box.set_min_children_per_line(2)
    tsec.append(app_box)
    app_checks = {}
    for app, (title, _pkg) in data.APPS.items():
        check = Gtk.CheckButton(label=title)
        app_box.append(check)
        app_checks[app] = check
    apply_btn = ui.button("Apply scheme", lambda: apply_scheme(), css="suggested-action")
    apply_btn.set_halign(Gtk.Align.END)
    tsec.append(apply_btn)
    scheme_combo.connect("notify::selected", lambda *_: refresh_schemes())

    def refresh_schemes():
        scheme = ui.dropdown_value(scheme_combo)
        repos, apps = data.SCHEMES[scheme]
        licenses = sorted({lic for key, lic in data.LICENSES.items() if key in repos})
        source_label.set_text(f"From: {repos}  ·  License: {', '.join(licenses) or 'see repository'}")
        for app, check in app_checks.items():
            title, package = data.APPS[app]
            has_theme = app in apps
            installed = fn.is_installed(package)
            check.set_sensitive(has_theme)
            check.set_active(has_theme and installed)
            note = "" if has_theme and installed else (" (not installed)" if has_theme else " (no theme)")
            check.set_label(title + note)

    def apply_scheme():
        scheme = ui.dropdown_value(scheme_combo)
        apps = [a for a, c in app_checks.items() if c.get_active() and c.get_sensitive()]
        if not apps:
            win.notify("Tick at least one app")
            return
        urls = [u for a in apps for u in data.SCHEMES[scheme][1][a]]

        def go():
            win.notify(f"Downloading {scheme}…")
            ui.async_call(lambda: df.apply_theme(scheme, apps), done)

        def done(results):
            lines = [f"{'✓' if ok else '✗'} {data.APPS[app][0]}: {note}" for app, ok, note in results or []]
            ui.message(win, f"{scheme} applied" if all(r[1] for r in results or []) else f"{scheme}: some failed",
                       "\n".join(lines))
        ui.confirm(win, f"Apply {scheme}", f"Download {len(urls)} file(s) and set up: "
                   f"{', '.join(data.APPS[a][0] for a in apps)}.", go, details="\n".join(urls), yes_label="Apply")

    # ── Shell and terminal ──
    hsec = ui.section(box, "Shell and terminal")
    hsec.append(ui.row("Bash extras", "History, colours, xbps and runit shortcuts, starship when installed. "
                       "Added as one line in ~/.bashrc.",
                       ui.button("Install", lambda: simple(df.bash_steps_python, "Bash extras installed"))))
    hsec.append(ui.row("Fish extras", "The same shortcuts as fish abbreviations (~/.config/fish/conf.d/vtt.fish).",
                       ui.button("Install", lambda: simple(df.fish_install, "Fish extras installed"))))
    hsec.append(ui.row("Zsh", "Plugins and a starter ~/.zshrc are on the Shells page.",
                       ui.button("Open Shells page", lambda: win.show_page("shells"))))

    star_combo = ui.dropdown(df.STARSHIP_FALLBACK)
    ui.async_call(df.starship_presets, lambda names: names and ui.dropdown_set_items(star_combo, names))
    star_btn = ui.button("Apply", lambda: apply_starship())
    hsec.append(ui.row("Starship prompt", "Writes ~/.config/starship.toml from a built-in preset. Nerd Font presets "
                       "need a Nerd Font (Appearance → Coding fonts).", star_combo, star_btn))

    ff_presets = df.fastfetch_presets()
    ff_combo = ui.dropdown(list(ff_presets) or ["(install fastfetch)"])
    ff_btns = (ui.button("Preview", lambda: preview_ff()), ui.button("Apply", lambda: apply_ff()))
    hsec.append(ui.row("fastfetch", "Pick a system-info layout (it shows Void's logo).", ff_combo, *ff_btns))

    nvim_combo = ui.dropdown(list(df.NVIM_STARTERS))
    hsec.append(ui.row("Neovim starter", "kickstart.nvim (small, well commented, MIT) or LazyVim (full IDE, "
                       "Apache-2.0). Your current Neovim config and data are moved to *.vtt-<date>.bak.",
                       nvim_combo, ui.button("Install", lambda: runner.run_task(
                           win, f"Neovim: {ui.dropdown_value(nvim_combo)}",
                           df.nvim_steps(ui.dropdown_value(nvim_combo))))))
    hsec.append(ui.row("Oh my tmux!", "A complete tmux setup (gpakosz/.tmux, MIT) installed in ~/.config/tmux.",
                       ui.button("Install", lambda: runner.run_task(win, "Oh my tmux!", df.tmux_steps()))))

    bsec = ui.section(box, "Backups")
    bsec.append(ui.row("Backups in your home", "Every file this page replaced.",
                       ui.button("Show", lambda: ui.show_text(win, "Backups",
                                                              "\n".join(df.list_user_backups()) or "none"))))

    def simple(func, msg):
        try:
            path = func()
            win.notify(f"{msg}: {path}")
        except OSError as err:
            ui.message(win, "Failed", str(err))

    def apply_starship():
        if not fn.which("starship"):
            runner.run_task(win, "Install starship", [("Install starship", [fn.xi("starship")])],
                            on_done=lambda ok: refresh())
            return
        preset = ui.dropdown_value(star_combo)
        try:
            path = df.starship_apply(preset)
            win.notify(f"Starship preset {preset} → {path}. Open a new terminal.")
        except (OSError, RuntimeError) as err:
            ui.message(win, "Starship", str(err))

    def preview_ff():
        path = ff_presets.get(ui.dropdown_value(ff_combo))
        if path:
            ui.async_call(lambda: df.fastfetch_preview(path),
                          lambda out: ui.show_text(win, f"fastfetch: {ui.dropdown_value(ff_combo)}", out or ""))

    def apply_ff():
        if not fn.which("fastfetch"):
            runner.run_task(win, "Install fastfetch", [("Install fastfetch", [fn.xi("fastfetch")])],
                            on_done=lambda ok: refresh())
            return
        path = ff_presets.get(ui.dropdown_value(ff_combo))
        if path:
            simple(lambda: df.fastfetch_apply(path), "fastfetch preset installed")

    def refresh():
        fn.invalidate_pkg_cache()
        latest = df.fastfetch_presets()
        if list(latest) != list(ff_presets):
            ff_presets.clear()
            ff_presets.update(latest)
            ui.dropdown_set_items(ff_combo, list(ff_presets) or ["(install fastfetch)"])
        for program, (status, btn, files) in starter_rows.items():
            installed, rows = df.starter_status(program)
            found = [r for r in rows if r[0]]
            have = any(r[2] for r in rows)
            if not installed:
                ui.set_pill(status, "not installed", "off")
            elif not found:
                ui.set_pill(status, "no default found", "warn")
            elif have:
                ui.set_pill(status, "you have one", "ok")
            else:
                ui.set_pill(status, "ready to copy", "warn")
            btn.set_sensitive(bool(found))
            files.set_text("\n".join(f"→ ~/{dest}" for _c, dest, _x in data.STARTERS[program][1]))
        star_btn.set_label("Apply" if fn.which("starship") else "Install starship")
        ff_btns[1].set_label("Apply" if fn.which("fastfetch") else "Install fastfetch")
        ff_btns[0].set_sensitive(bool(ff_presets) and bool(fn.which("fastfetch")))
        refresh_schemes()

    outer.vtt_refresh = refresh
    GLib.idle_add(lambda: (refresh(), False)[1])
    return outer
