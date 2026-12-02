# ============================================================
# Void Linux Tweak Tool - Performance page
# ============================================================
"""Memory, power and storage tuning."""

import functions as fn
import performance as perf
import runner
import ui


def build(win):
    """Build the Performance page."""
    outer, box = ui.page("Performance", "Memory, power and disk tweaks. Every change can be undone here.")

    zsec = ui.section(box, "Compressed swap in RAM (zram)",
                      "zramen creates a compressed swap device in memory: more usable RAM, far faster than disk swap.")
    zram_status = ui.pill()
    size_combo = ui.dropdown(["25", "50", "75", "100"])
    algo_combo = ui.dropdown(["zstd", "lz4", "lzo-rle"])
    zsec.append(ui.row("Status", "", zram_status))
    zsec.append(ui.row("Size", "Percent of RAM (it is compressed, so 50% holds much more).", size_combo))
    zsec.append(ui.row("Compression", "zstd compresses best; lz4 is fastest.", algo_combo))
    zsec.append(ui.hbox(ui.button("Turn off", lambda: runner.run_task(win, "Disable zram", perf.zram_disable_steps(),
                                                                      on_done=lambda ok: refresh(), destructive=True)),
                        ui.button("Apply", lambda: zram_apply(), css="suggested-action")))

    def zram_apply():
        steps = perf.zram_steps(ui.dropdown_value(size_combo), ui.dropdown_value(algo_combo))
        runner.run_task(win, "Set up zram", steps, on_done=lambda ok: refresh())

    msec = ui.section(box, "Memory")
    earlyoom = ui.PackageCard(win, "earlyoom", "Ends the biggest process before the system freezes when memory "
                              "runs out.", ["earlyoom"], post_install=fn.sv_enable_cmd("earlyoom"))
    msec.append(earlyoom.widget)
    swap_label = ui.label("", css="vtt-dim")
    swap_combo = ui.dropdown(["10", "30", "60", "100", "150"])
    msec.append(ui.row("Swappiness", "How eagerly the kernel swaps. Lower keeps apps in RAM; with zram, "
                       "100–150 is common. Default 60.", swap_label, swap_combo,
                       ui.button("Apply", lambda: runner.run_task(
                           win, "Set swappiness", perf.sysctl_steps({"vm.swappiness": ui.dropdown_value(swap_combo)}),
                           on_done=lambda ok: refresh()))))

    psec = ui.section(box, "Power", "Use tlp or power-profiles-daemon, not both.")
    power_rows = {}
    for name, desc in (("tlp", "Automatic laptop power saving, tuned for battery life."),
                       ("power-profiles-daemon", "Balanced / performance / power-saver switch, used by GNOME "
                                                 "and KDE.")):
        status = ui.pill()
        psec.append(ui.row(name, desc, status, ui.button("Use", lambda n=name: runner.run_task(
            win, f"Use {n}", perf.power_steps(n), on_done=lambda ok: refresh()))))
        power_rows[name] = status
    psec.append(ui.row("Neither", "Turn both off.", ui.button("Turn off", lambda: runner.run_task(
        win, "Power daemons off", perf.power_steps(None), on_done=lambda ok: refresh(), destructive=True))))
    thermald = ui.PackageCard(win, "thermald", "Intel thermal management (laptops with Intel CPUs).",
                              ["thermald"], post_install=fn.sv_enable_cmd("dbus") + fn.sv_enable_cmd("thermald"))
    psec.append(thermald.widget)

    ssec = ui.section(box, "Storage")
    trim_status = ui.pill()
    ssec.append(ui.row("Weekly SSD trim", "Runs fstrim on all mounted filesystems every week via cron. "
                       "Keeps SSDs fast.", trim_status,
                       ui.button("Turn off", lambda: runner.run_task(win, "Weekly trim off", perf.fstrim_steps(False),
                                                                     on_done=lambda ok: refresh())),
                       ui.button("Turn on", lambda: runner.run_task(win, "Weekly trim on", perf.fstrim_steps(True),
                                                                    on_done=lambda ok: refresh()))))

    def refresh():
        fn.invalidate_pkg_cache()
        installed, enabled, devices, size, algo = perf.zram_state()
        if devices:
            ui.set_pill(zram_status, f"active: {devices}", "ok")
        elif enabled:
            ui.set_pill(zram_status, "enabled, no device yet", "warn")
        else:
            ui.set_pill(zram_status, "off", "off")
        ui.dropdown_set_items(size_combo, sorted({"25", "50", "75", "100", size}, key=int), size)
        ui.dropdown_set_items(algo_combo, sorted({"zstd", "lz4", "lzo-rle", algo}), algo)
        swappiness = perf.current_sysctl("vm.swappiness") or "?"
        swap_label.set_text(f"now {swappiness}")
        ui.dropdown_set_items(swap_combo, sorted({"10", "30", "60", "100", "150"} | (
            {swappiness} if swappiness.isdigit() else set()), key=int), swappiness)
        state = perf.power_state()
        for name, status in power_rows.items():
            ui.set_pill(status, "enabled" if state[name] else ("installed" if fn.is_installed(name) else "off"),
                        "ok" if state[name] else "off")
        earlyoom.refresh()
        thermald.refresh()
        on = perf.fstrim_enabled()
        ui.set_pill(trim_status, "on" if on else "off", "ok" if on else "off")

    outer.vtt_refresh = refresh
    refresh()
    return outer
