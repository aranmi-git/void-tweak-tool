# ============================================================
# Void Linux Tweak Tool - Kernels page
# ============================================================
"""Install, remove and clean up kernels."""

from gi.repository import GLib, Gtk

import functions as fn
import kernel
import runner
import ui


def build(win):
    """Build the Kernels page."""
    outer, box = ui.page(
        "Kernels",
        "Void packages each kernel series separately (linux6.12, linux6.6 …). The 'linux' meta package "
        "follows the current default series; 'linux-lts' follows the long-term one.")

    sec = ui.section(box, "Installed kernels")
    running = ui.label("", css="vtt-mono")
    sec.append(ui.row("Running", "", running))
    meta_label = ui.label("", css="vtt-mono", wrap=True)
    sec.append(ui.row("Meta package", "Decides which series new updates bring in.", meta_label))
    installed_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    sec.append(installed_box)

    asec = ui.section(box, "Install another series", "Series offered by your repositories.")
    avail_combo = ui.dropdown(["(loading…)"])
    avail_combo.set_hexpand(True)
    asec.append(ui.hbox(avail_combo, ui.button("Install", lambda: install_selected(), css="suggested-action")))
    avail = []

    msec = ui.section(box, "Default kernel track")
    for target, text in (("linux", "Standard — the series Void currently recommends"),
                         ("linux-lts", "Long-term support — fewer big jumps"),
                         ("linux-mainline", "Mainline — newest kernel, least tested")):
        msec.append(ui.row(target, text, ui.button("Use", lambda t=target: switch_meta(t))))

    csec = ui.section(box, "Clean up and rebuild")
    old_label = ui.label("", css="vtt-dim", wrap=True)
    csec.append(ui.row("Old kernel files", "Kernels left in /boot after their package was updated (vkpurge).",
                       old_label, ui.button("Remove all", lambda: purge())))
    csec.append(ui.row("Rebuild initramfs", "Run dracut and boot loader hooks again for every installed series.",
                       ui.button("Rebuild", lambda: runner.run_task(win, "Rebuild initramfs",
                                                                    kernel.initramfs_steps()))))

    gsec = None
    cmdline_entry = None
    if kernel.grub_installed():
        gsec = ui.section(box, "Kernel command line (GRUB)",
                          "GRUB_CMDLINE_LINUX_DEFAULT in /etc/default/grub. Applied with update-grub.")
        cmdline_entry = ui.entry(kernel.grub_cmdline())
        cmdline_entry.set_hexpand(True)
        gsec.append(ui.hbox(cmdline_entry, ui.button("Apply", lambda: apply_cmdline(), css="suggested-action")))

    def apply_cmdline():
        value = cmdline_entry.get_text().strip()
        runner.run_task(win, "Set kernel command line", kernel.grub_cmdline_steps(value))

    def install_selected():
        index = avail_combo.get_selected()
        if index >= len(avail):
            return
        name = avail[index][0]
        if fn.is_installed(name):
            win.notify(f"{name} is already installed")
            return
        runner.run_task(win, f"Install {name}", kernel.install_steps(name), on_done=lambda ok: refresh())

    def remove(name):
        if name == kernel.running_series():
            ui.message(win, "Kernel in use", f"{name} is the running kernel. Boot another kernel first.")
            return
        if len(kernel.installed_series()) <= 1:
            ui.message(win, "Last kernel", "This is the only installed kernel. Install another one first.")
            return
        runner.run_task(win, f"Remove {name}", kernel.remove_steps(name), destructive=True,
                        on_done=lambda ok: refresh())

    def switch_meta(target):
        runner.run_task(win, f"Use {target}", kernel.switch_meta_steps(target), on_done=lambda ok: refresh(),
                        message=f"Make {target} the package that brings in kernel updates.\n\n"
                                "Kernels already installed stay installed; remove old series yourself "
                                "once the new one boots.")

    def purge():
        runner.run_task(win, "Remove old kernels", [("vkpurge rm all", ["vkpurge list", "vkpurge rm all"])],
                        destructive=True, on_done=lambda ok: refresh())

    def show(data):
        series, metas, targets, olds, available = data
        running.set_text(fn.running_kernel())
        meta_label.set_text(", ".join(f"{m} → {targets.get(m) or '?'}" for m in metas) or "none installed")
        child = installed_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            installed_box.remove(child)
            child = nxt
        run_series = kernel.running_series()
        for name, ver in series:
            tag = ui.pill("running", "ok") if name == run_series else None
            hdr = " + headers" if fn.is_installed(f"{name}-headers") else ""
            btn = ui.button("Remove", lambda n=name: remove(n))
            btn.set_sensitive(name != run_series)
            installed_box.append(ui.row(f"{name}  {ver}", f"package {name}{hdr}", tag, btn))
        if not series:
            installed_box.append(ui.label("No linuxX.Y packages found.", css="vtt-dim"))
        old_label.set_text(", ".join(olds) if olds else "none")
        avail.clear()
        avail.extend(available)
        labels = [f"{n}  {v}" + ("  (installed)" if fn.is_installed(n) else "") for n, v, _d in available]
        ui.dropdown_set_items(avail_combo, labels or ["(no repository data — sync first)"])

    def collect():
        fn.installed_packages(refresh=True)
        metas = kernel.installed_meta()
        return (kernel.installed_series(), metas, {m: kernel.meta_target(m) for m in metas},
                kernel.vkpurge_list(), kernel.available_series())

    def refresh():
        ui.async_call(collect, lambda d: d and show(d))

    outer.vtt_refresh = refresh
    GLib.idle_add(lambda: (refresh(), False)[1])
    return outer
