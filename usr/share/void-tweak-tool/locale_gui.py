# ============================================================
# Void Linux Tweak Tool - Locale & time page
# ============================================================
"""Language, keyboard, timezone, clock and hostname."""

from gi.repository import Gtk

import functions as fn
import locale_settings as ls
import runner
import ui


def build(win):
    """Build the Locale & time page."""
    outer, box = ui.page("Locale & time", "Language, keyboard layout, timezone and the machine's name.")

    def guarded(action, done_msg):
        if not fn.is_root():
            ui.message(win, "Root required", "Changing system settings needs root.")
            return
        try:
            action()
            win.notify(done_msg)
        except (OSError, ValueError) as err:
            fn.log_error(str(err))
            ui.message(win, "Could not apply", str(err))
        refresh()

    # ── Locales ──
    lsec = ui.section(box, "Language")
    lang_combo = ui.dropdown(["…"])
    lsec.append(ui.row("System language (LANG)", "Written to /etc/locale.conf. Applies at next login.",
                       lang_combo, ui.button("Apply", lambda: apply_lang())))
    gen_box = None
    if ls.libc_locales() and not fn.is_musl():
        lsec.append(ui.label("Generated glibc locales — tick the ones you need, then Generate.", css="vtt-dim"))
        search = Gtk.SearchEntry()
        search.set_placeholder_text("Filter locales (e.g. nl_ or UTF-8)")
        lsec.append(search)
        gen_box = Gtk.FlowBox()
        gen_box.set_selection_mode(Gtk.SelectionMode.NONE)
        gen_box.set_max_children_per_line(4)
        gen_box.set_min_children_per_line(2)
        checks = {}
        for entry, on in ls.libc_locales():
            name = entry.split()[0]
            check = Gtk.CheckButton(label=entry)
            check.set_active(on)
            checks[name] = check
            gen_box.append(check)
        gen_box.set_filter_func(lambda child: search.get_text().lower() in
                                child.get_child().get_label().lower())
        search.connect("search-changed", lambda *_: gen_box.invalidate_filter())
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_min_content_height(180)
        scrolled.set_child(gen_box)
        lsec.append(scrolled)
        gen_button = ui.button("Generate selected locales", lambda: generate(), css="suggested-action")
        gen_button.set_halign(Gtk.Align.END)
        lsec.append(gen_button)

        def generate():
            wanted = [name for name, check in checks.items() if check.get_active()]
            if not wanted:
                ui.message(win, "No locale", "Select at least one locale.")
                return
            if not fn.is_root():
                ui.message(win, "Root required", "Generating locales needs root.")
                return
            runner.run_task(win, "Generate locales", ls.locale_steps(wanted), on_done=lambda ok: refresh(),
                            message="Enable these locales in /etc/default/libc-locales and generate them:\n"
                                    + ", ".join(wanted))
    elif fn.is_musl():
        lsec.append(ui.label("musl has no locale generation; LANG only selects message translations.",
                             css="vtt-dim", wrap=True))

    def apply_lang():
        value = ui.dropdown_value(lang_combo)
        if value and not value.startswith("…"):
            guarded(lambda: ls.set_lang(value), f"LANG set to {value}")

    # ── Keyboard ──
    ksec = ui.section(box, "Keyboard")
    keymaps = ls.console_keymaps() or ["us"]
    keymap_combo = ui.dropdown(keymaps)
    ksec.append(ui.row("Console keymap", "KEYMAP in /etc/rc.conf (text consoles).", keymap_combo,
                       ui.button("Apply", lambda: guarded(lambda: ls.set_keymap(ui.dropdown_value(keymap_combo)),
                                                          "Console keymap set"))))
    layouts = ls.x11_layouts()
    layout_combo = ui.dropdown(layouts)
    variant_entry = ui.entry("", "variant (optional)")
    variant_entry.set_width_chars(12)
    ksec.append(ui.row("X11 keyboard layout", "System-wide layout for X11 sessions and login screens.",
                       layout_combo, variant_entry,
                       ui.button("Apply", lambda: guarded(
                           lambda: ls.set_x11_layout(ui.dropdown_value(layout_combo), variant_entry.get_text().strip()),
                           "X11 layout written — restart X to use it"))))

    # ── Time ──
    tsec = ui.section(box, "Time")
    zones = ls.timezones() or ["UTC"]
    zone_combo = ui.dropdown(zones)
    tsec.append(ui.row("Timezone", "Links /etc/localtime to the zone.", zone_combo,
                       ui.button("Apply", lambda: guarded(lambda: ls.set_timezone(ui.dropdown_value(zone_combo)),
                                                          "Timezone changed"))))
    clock_combo = ui.dropdown(["UTC", "localtime"])
    tsec.append(ui.row("Hardware clock", "Keep UTC unless you dual-boot with Windows.", clock_combo,
                       ui.button("Apply", lambda: guarded(
                           lambda: ls.set_hardware_clock(ui.dropdown_value(clock_combo)),
                           "Hardware clock setting saved (applies at boot)"))))

    # ── Hostname ──
    hsec = ui.section(box, "Network name")
    host_entry = ui.entry()
    hsec.append(ui.row("Hostname", "/etc/hostname", host_entry,
                       ui.button("Apply", lambda: guarded(lambda: ls.set_hostname(host_entry.get_text().strip()),
                                                          "Hostname changed"))))

    def refresh():
        names = ls.enabled_locales() if not fn.is_musl() else []
        lang = ls.current_lang()
        options = sorted(set(names + ([lang] if lang else []) + ["C.UTF-8"]))
        ui.dropdown_set_items(lang_combo, options, lang or "C.UTF-8")
        if ls.current_keymap() in keymaps:
            keymap_combo.set_selected(keymaps.index(ls.current_keymap()))
        layout = ls.x11_layout() or "us"
        if layout in layouts:
            layout_combo.set_selected(layouts.index(layout))
        if ls.current_timezone() in zones:
            zone_combo.set_selected(zones.index(ls.current_timezone()))
        clock_combo.set_selected(1 if ls.hardware_clock().lower() == "localtime" else 0)
        host_entry.set_text(ls.hostname())

    outer.vtt_refresh = refresh
    refresh()
    return outer
