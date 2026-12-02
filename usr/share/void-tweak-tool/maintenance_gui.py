# ============================================================
# Void Linux Tweak Tool - Maintenance page
# ============================================================
"""Updates, cache, orphans, package database repair."""

import glob
import os

import functions as fn
import runner
import status_gui
import ui


def orphans():
    """Packages installed as dependencies that nothing needs any more."""
    return [fn.split_pkgver(x.strip())[0] for x in fn.output(["xbps-query", "-O"]).splitlines() if x.strip()]


def vtt_backups():
    """Backup files this tool created under /etc."""
    return sorted(glob.glob(fn.p("/etc/**/*.vtt-*.bak"), recursive=True))


def build(win):
    """Build the Maintenance page."""
    outer, box = ui.page("Maintenance", "Keep the system updated, tidy and healthy.")

    usec = ui.section(box, "Updates")
    usec.append(ui.row("Update everything", "Sync, update xbps itself if needed, then all packages.",
                       ui.button("Update", lambda: status_gui.update_system(win), css="suggested-action")))
    usec.append(ui.row("Check for updates", "List updates without installing.",
                       ui.button("Check", lambda: status_gui.check_updates(win))))
    usec.append(ui.row("Sync repositories", "xbps-install -S",
                       ui.button("Sync", lambda: runner.run_task(win, "Sync repositories",
                                                                 [("Sync", ["xbps-install -Sy"])], confirm=False))))

    csec = ui.section(box, "Free up space")
    cache_label = ui.label("", css="vtt-dim")
    csec.append(ui.row("Package cache", "Remove downloaded packages that are no longer installed (xbps-remove -O).",
                       cache_label, ui.button("Clean", lambda: clean_cache())))
    orphan_label = ui.label("", css="vtt-dim", wrap=True)
    csec.append(ui.row("Orphaned packages", "Dependencies nothing needs any more (xbps-remove -o).",
                       orphan_label, ui.button("Show", lambda: show_orphans()),
                       ui.button("Remove", lambda: remove_orphans())))
    csec.append(ui.row("Old kernels", "Kernel files in /boot from earlier updates (vkpurge).",
                       ui.button("Remove", lambda: runner.run_task(
                           win, "Remove old kernels", [("vkpurge", ["vkpurge list", "vkpurge rm all"])],
                           destructive=True))))
    backup_label = ui.label("", css="vtt-dim")
    csec.append(ui.row("Tweak tool backups", "*.vtt-*.bak copies made before this tool edited a file.",
                       backup_label, ui.button("Show", lambda: ui.show_text(win, "Backups",
                                                                          "\n".join(vtt_backups()) or "none")),
                       ui.button("Delete", lambda: delete_backups())))

    rsec = ui.section(box, "Repair")
    rsec.append(ui.row("Check package database", "Verify files, dependencies and states of all packages "
                       "(xbps-pkgdb -a).",
                       ui.button("Check", lambda: runner.run_task(win, "Check package database",
                                                                  [("xbps-pkgdb -a", ["xbps-pkgdb -a -v"])]))))
    rsec.append(ui.row("Finish interrupted installs", "Configure packages left unpacked (xbps-reconfigure -a).",
                       ui.button("Run", lambda: runner.run_task(win, "Configure unpacked packages",
                                                                [("xbps-reconfigure -a", ["xbps-reconfigure -a"])]))))
    rsec.append(ui.row("Reconfigure all packages", "Run every package's configure script again "
                       "(xbps-reconfigure -fa). Slow; rebuilds initramfs, fonts, locales.",
                       ui.button("Run", lambda: runner.run_task(win, "Reconfigure all packages",
                                                                [("xbps-reconfigure -fa", ["xbps-reconfigure -fa"])]))))
    rsec.append(ui.row("Reinstall a package", "Force reinstall, e.g. after file corruption (xbps-install -f).",
                       ui.button("Reinstall…", lambda: ui.ask_text(
                           win, "Reinstall package", "Package name:",
                           lambda name: runner.run_task(win, f"Reinstall {name}",
                                                        [(f"Reinstall {name}",
                                                          [f"xbps-install -Syf {fn.shell_quote(name)}"])])))))
    rsec.append(ui.row("Reset repository keys", "Forget imported signing keys and import them again on the "
                       "next sync. Use after a 'signature verification failed' error.",
                       ui.button("Reset", lambda: runner.run_task(
                           win, "Reset repository keys",
                           [("Remove imported keys", ["ls /var/db/xbps/keys/ || true",
                                                      "rm -f /var/db/xbps/keys/*.plist"]),
                            ("Sync and import keys again", ["xbps-install -Sy"])], destructive=True))))
    rsec.append(ui.row("Alternatives", "Which package provides commands like vi, awk or sh (xbps-alternatives).",
                       ui.button("Show", lambda: ui.async_call(
                           lambda: fn.output(["xbps-alternatives", "-l"]),
                           lambda out: ui.show_text(win, "Alternatives", out or "No alternatives found.")))))

    def clean_cache():
        runner.run_task(win, "Clean package cache", [("xbps-remove -O", ["xbps-remove -Oy"])],
                        on_done=lambda ok: refresh())

    def show_orphans():
        ui.async_call(orphans, lambda items: ui.show_text(win, "Orphaned packages",
                                                          "\n".join(items or []) or "No orphans."))

    def remove_orphans():
        items = orphans()
        if not items:
            win.notify("No orphaned packages")
            return
        runner.run_task(win, "Remove orphaned packages", [("xbps-remove -o", ["xbps-remove -oy"])],
                        message="These packages will be removed:\n\n" + " ".join(items),
                        destructive=True, on_done=lambda ok: refresh())

    def delete_backups():
        files = vtt_backups()
        if not files:
            win.notify("No backups to delete")
            return

        def go():
            for path in files:
                try:
                    os.remove(path)
                except OSError as err:
                    fn.log_warn(f"{path}: {err}")
            fn.log_success(f"deleted {len(files)} backup files")
            win.notify(f"Deleted {len(files)} backups")
            refresh()
        ui.confirm(win, "Delete backups", f"Delete {len(files)} backup files?", go, details="\n".join(files),
                   yes_label="Delete", destructive=True)

    def collect():
        return fn.human_size(fn.dir_size("/var/cache/xbps")), orphans(), len(vtt_backups())

    def show(data):
        if not data:
            return
        cache, orphan_list, backups = data
        cache_label.set_text(cache)
        orphan_label.set_text(f"{len(orphan_list)} found" if orphan_list else "none")
        backup_label.set_text(str(backups))

    def refresh():
        ui.async_call(collect, show)

    outer.vtt_refresh = refresh
    refresh()
    return outer
