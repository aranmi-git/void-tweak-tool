# ============================================================
# Void Linux Tweak Tool - Status page
# ============================================================
"""Overview of the system plus quick health checks."""

import os

import functions as fn
import runner
import ui


def collect():
    """Gather status facts (runs in a worker thread)."""
    release = fn.os_release()
    pkgs = fn.installed_packages(refresh=True)
    repos = fn.configured_repositories()
    mirror = repos[0].split("/current")[0] if repos else "not configured"
    kernels = sorted(name for name in pkgs if name.startswith("linux") and name[5:6].isdigit()
                     and "-headers" not in name)
    broken = []
    rc, out = fn.run(["xbps-query", "-l"], timeout=60)
    if rc == 0:
        broken = [line.split()[1] for line in out.splitlines() if line[:2] not in ("ii", "") and len(line.split()) > 1]
    try:
        mem = {}
        for line in fn.read_lines("/proc/meminfo"):
            key, val = line.split(":", 1)
            mem[key] = int(val.split()[0]) * 1024
        mem_text = f"{fn.human_size(mem['MemTotal'] - mem['MemAvailable'])} / {fn.human_size(mem['MemTotal'])}"
    except (KeyError, ValueError):
        mem_text = "?"
    disk = os.statvfs(fn.p("/"))
    disk_text = (f"{fn.human_size((disk.f_blocks - disk.f_bavail) * disk.f_frsize)} / "
                 f"{fn.human_size(disk.f_blocks * disk.f_frsize)}")
    cpu = "?"
    for line in fn.read_lines("/proc/cpuinfo"):
        if line.startswith("model name"):
            cpu = line.split(":", 1)[1].strip()
            break
    return {
        "System": release.get("PRETTY_NAME", "unknown"),
        "Architecture": fn.xbps_arch(),
        "C library": fn.libc_name(),
        "Running kernel": fn.running_kernel(),
        "Installed kernel series": ", ".join(kernels) or "none found",
        "Init": "runit" if fn.which("runsvdir") or os.path.isdir(fn.p("/etc/runit")) else "unknown",
        "Hostname": fn.read_file("/etc/hostname").strip() or os.uname().nodename,
        "Uptime": fn.uptime_text(),
        "CPU": cpu,
        "Memory used": mem_text,
        "Root filesystem used": disk_text,
        "Packages installed": str(len(pkgs)),
        "Services enabled": str(len(fn.enabled_services())),
        "Session": "Wayland" if fn.is_wayland() else "X11 / other",
        "Mirror": mirror,
        "Repositories": "\n".join(repos) or "none",
        "_broken": broken,
        "_pending": fn.pending_boot_actions(),
    }


def build(win):
    """Build the Status page."""
    outer, box = ui.page("Status", "A quick look at this Void Linux system.")
    info = ui.section(box, "System")
    grid = ui.label("Loading…", css="vtt-mono", selectable=True, wrap=True)
    info.append(grid)

    health = ui.section(box, "Health", "Problems found on this system show up here.")
    health_label = ui.label("Checking…", wrap=True)
    health.append(health_label)

    actions = ui.section(box, "Quick actions")
    actions.append(ui.row(
        "Update the whole system", "xbps-install -Su (updates xbps itself first when needed)",
        ui.button("Update", lambda: update_system(win), css="suggested-action")))
    actions.append(ui.row(
        "Check for updates", "List what would be updated, without installing or changing anything.",
        ui.button("Check", lambda: check_updates(win))))
    actions.append(ui.row(
        "Restarts needed", "Processes still running old libraries after an update (xcheckrestart from xtools).",
        ui.button("Check", lambda: check_restart(win))))

    def show(data):
        if not data:
            grid.set_text("Could not read system information.")
            return
        width = max(len(k) for k in data if not k.startswith("_"))
        lines = []
        for key, val in data.items():
            if key.startswith("_"):
                continue
            first, *rest = str(val).split("\n")
            lines.append(f"{key.ljust(width)}  {first}")
            lines.extend(" " * (width + 2) + extra for extra in rest)
        grid.set_text("\n".join(lines))
        problems = []
        if data["_broken"]:
            problems.append("Packages not fully installed (run Maintenance → Check package database): "
                            + ", ".join(data["_broken"][:15]))
        if data["_pending"]:
            problems.append("Changes waiting for the next reboot: " + ", ".join(data["_pending"]))
        if not fn.is_void():
            problems.append("os-release does not report Void Linux.")
        if fn.is_root() and not fn.which("xbps-install"):
            problems.append("xbps-install was not found in PATH.")
        if fn.service_exists("polkitd") and not fn.service_enabled("polkitd"):
            problems.append("polkitd is not enabled: graphical password prompts (and this tool's launcher) need it. "
                            "Enable it on the Services page.")
        if fn.service_exists("dbus") and not fn.service_enabled("dbus"):
            problems.append("dbus is not enabled: most desktops need it. Enable it on the Services page.")
        health_label.set_text("\n\n".join(problems) if problems else "No problems found. ✓")

    def refresh():
        ui.async_call(collect, show)

    outer.vtt_refresh = refresh
    refresh()
    return outer


def update_system(win):
    """Full update, updating xbps first (xbps refuses -Su when itself is outdated)."""
    runner.run_task(win, "Update system", [
        ("Sync repositories", ["xbps-install -S"]),
        ("Update xbps itself if needed", ["xbps-install -uy xbps || true"]),
        ("Update all packages", ["xbps-install -uy"]),
        ("Show processes using deleted files", ["command -v xcheckrestart >/dev/null && xcheckrestart || true"]),
    ])


def check_updates(win):
    """List pending updates."""
    def work():
        # -M keeps the fetched index in memory, so this needs no root and changes nothing
        _rc, out = fn.run(["xbps-install", "-Mnu"], timeout=180)
        return out.strip()

    def done(text):
        if not text:
            ui.message(win, "Updates", "The system is up to date.")
            return
        lines = [x.split()[0] for x in text.splitlines() if x.strip()]
        ui.show_text(win, f"{len(lines)} updates available", "\n".join(lines))
    win.notify("Checking for updates…")
    ui.async_call(work, done)


def check_restart(win):
    """xcheckrestart output."""
    if not fn.which("xcheckrestart"):
        runner.run_task(win, "Install xtools", [("Install xtools", [fn.xi("xtools")])],
                        message="xcheckrestart is part of xtools, which is not installed. Install it now?")
        return
    ui.async_call(lambda: fn.output(["xcheckrestart"], timeout=60),
                  lambda out: ui.show_text(win, "Processes needing a restart", out or "Nothing needs a restart."))
