# ============================================================
# Void Linux Tweak Tool - Logging page
# ============================================================
"""socklog setup and a simple log viewer (Void has no journal)."""

import os

from gi.repository import Gtk

import functions as fn
import runner
import ui

SOCKLOG_DIR = "/var/log/socklog"


def socklog_steps():
    """Install and enable socklog, as the Void handbook describes."""
    user = fn.sudo_username
    steps = [("Install socklog-void", [fn.xi("socklog-void")])]
    steps += [(f"Enable {s}", fn.sv_enable_cmd(s)) for s in ("socklog-unix", "nanoklogd")]
    steps.append((f"Let {user} read the logs (group socklog)", [f"usermod -aG socklog {fn.shell_quote(user)}"]))
    return steps


def log_sources():
    """{label: path} of readable logs."""
    sources = {}
    try:
        for name in sorted(os.listdir(fn.p(SOCKLOG_DIR))):
            path = f"{SOCKLOG_DIR}/{name}/current"
            if os.path.isfile(fn.p(path)):
                sources[f"socklog: {name}"] = path
    except OSError:
        pass
    sources["Kernel ring buffer (dmesg)"] = "dmesg"
    sources["Void Linux Tweak Tool session log"] = "/var/log/void-tweak-tool/session.log"
    return sources


def tail(path, lines=400):
    """Last lines of a log file (or dmesg)."""
    if path == "dmesg":
        out = fn.output(["dmesg", "--ctime"]) or fn.output(["dmesg"])
        return "\n".join(out.splitlines()[-lines:]) or "dmesg returned nothing (needs root)."
    text = fn.read_file(path)
    if not text:
        return f"{path} is empty or unreadable."
    return "\n".join(text.splitlines()[-lines:])


def build(win):
    """Build the Logging page."""
    outer, box = ui.page("Logging", "Void does not log to a journal by default. socklog collects system "
                                    "and kernel messages into /var/log/socklog.")
    sec = ui.section(box, "System logger (socklog)")
    status = ui.pill()
    sec.append(ui.row("socklog-void", "Services socklog-unix and nanoklogd; your user joins group socklog.",
                      status, ui.button("Set up", lambda: runner.run_task(win, "Set up socklog", socklog_steps(),
                                                                          on_done=lambda ok: refresh()),
                                        css="suggested-action")))

    vsec = ui.section(box, "Log viewer")
    combo = ui.dropdown(["…"])
    combo.set_hexpand(True)
    vsec.append(ui.hbox(combo, ui.button("Reload", lambda: load()),
                        ui.button("Follow in terminal", lambda: follow())))
    scrolled, view = ui.text_view("")
    scrolled.set_min_content_height(380)
    vsec.append(scrolled)
    sources = {}

    def load():
        label = ui.dropdown_value(combo)
        path = sources.get(label)
        if not path:
            return
        ui.async_call(tail, lambda text: show_text(text or ""), path)

    def show_text(text):
        buf = view.get_buffer()
        buf.set_text(text)
        view.scroll_to_iter(buf.get_end_iter(), 0, False, 0, 0)

    def follow():
        label = ui.dropdown_value(combo)
        path = sources.get(label, "")
        if path == "dmesg":
            runner.open_in_terminal(win, "dmesg -w")
        elif path.startswith(SOCKLOG_DIR):
            runner.open_in_terminal(win, f"svlogtail {path.split('/')[-2]}")
        elif path:
            runner.open_in_terminal(win, f"tail -f {fn.shell_quote(path)}")

    combo.connect("notify::selected", lambda *_: load())

    def refresh():
        fn.invalidate_pkg_cache()
        installed = fn.is_installed("socklog-void")
        on = fn.service_enabled("socklog-unix")
        if installed and on:
            ui.set_pill(status, "active", "ok")
        elif installed:
            ui.set_pill(status, "installed, not enabled", "warn")
        else:
            ui.set_pill(status, "not installed", "off")
        sources.clear()
        sources.update(log_sources())
        ui.dropdown_set_items(combo, list(sources))
        load()

    outer.vtt_refresh = refresh
    refresh()
    view.set_halign(Gtk.Align.FILL)
    return outer
