#!/usr/bin/env python3
# ============================================================
# Void Linux Tweak Tool
# A Void Linux remake of ArchLinux Tweak Tool
# (original authors: Erik Dubois, Brad Heffernan, Cameron Percival)
# License: GPL-3.0-or-later
# ============================================================
"""Entry point."""

import argparse
import os
import signal
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

# Child output (xbps, sv) must stay readable even on a non-UTF-8 locale.
_loc = os.environ.get("LC_ALL") or os.environ.get("LC_CTYPE") or os.environ.get("LANG") or ""
if "utf-8" not in _loc.lower() and "utf8" not in _loc.lower():
    os.environ["LC_ALL"] = "C.UTF-8"

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

import functions as fn  # noqa: E402

LOCK = "/run/void-tweak-tool.lock"


def parse_args():
    """Command line options."""
    parser = argparse.ArgumentParser(prog="void-tweak-tool", description=fn.APP_NAME)
    parser.add_argument("--debug", action="store_true", help="print every command that is run")
    parser.add_argument("--page", help="open this page first (e.g. services, repos, kernels)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {fn.VERSION}")
    return parser.parse_args()


def take_lock():
    """Refuse a second root instance (GTK cannot see the first one through pkexec)."""
    if not fn.is_root():
        return True
    try:
        if os.path.exists(LOCK):
            pid = int(open(LOCK, encoding="utf-8").read().strip() or 0)
            if pid and os.path.exists(f"/proc/{pid}"):
                return False
        with open(LOCK, "w", encoding="utf-8") as handle:
            handle.write(str(os.getpid()))
    except (OSError, ValueError):
        pass
    return True


def release_lock():
    """Remove the lock file."""
    try:
        if fn.is_root() and open(LOCK, encoding="utf-8").read().strip() == str(os.getpid()):
            os.remove(LOCK)
    except OSError:
        pass


def main():
    """Start the application."""
    args = parse_args()
    fn.DEBUG = args.debug
    fn.init_session_log()
    fn.log_section(f"{fn.APP_NAME} {fn.VERSION}")
    fn.log_info(f"user: {fn.sudo_username}  home: {fn.home}  libc: {fn.libc_name()}  root: {fn.is_root()}")
    if not Gtk.init_check():
        fn.log_error("cannot open the display. Start the tool with 'void-tweak-tool' from your desktop session.")
        return 1
    if not take_lock():
        print("Void Linux Tweak Tool is already running.")
        return 0

    import gui

    app = Gtk.Application(application_id=fn.APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def on_activate(application):
        window = gui.MainWindow(application, start_page=args.page)
        window.present()

    app.connect("activate", on_activate)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, lambda: (app.quit(), False)[1])
    try:
        return app.run([sys.argv[0]])
    finally:
        release_lock()
        fn.log_info("bye")


if __name__ == "__main__":
    sys.exit(main())
