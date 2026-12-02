# ============================================================
# Void Linux Tweak Tool - Shells page
# ============================================================
"""Install shells, change the login shell, starter configs."""

import os
import shutil

from gi.repository import Gtk

import functions as fn
import ui


def login_shell(user):
    """Shell field of /etc/passwd."""
    for line in fn.read_lines("/etc/passwd"):
        parts = line.split(":")
        if parts[0] == user and len(parts) >= 7:
            return parts[6]
    return ""


def valid_shells():
    """Entries of /etc/shells that exist."""
    shells = []
    for line in fn.read_lines("/etc/shells"):
        line = line.strip()
        if line and not line.startswith("#") and line not in shells and os.path.exists(fn.p(line)):
            shells.append(line)
    return shells or ["/bin/bash"]


def build(win):
    """Build the Shells page."""
    outer, box = ui.page("Shells", "Install shells and choose which one opens in your terminal.")

    sec = ui.section(box, "Login shell")
    users = fn.list_human_users() or [fn.sudo_username]
    user_combo = ui.dropdown(users, fn.sudo_username)
    current = ui.label("", css="vtt-mono")
    shell_combo = ui.dropdown(valid_shells())
    sec.append(ui.row("User", "", user_combo))
    sec.append(ui.row("Current shell", "", current))
    sec.append(ui.row("New shell", "Takes effect at the next login.", shell_combo,
                      ui.button("Change", lambda: change(), css="suggested-action")))
    user_combo.connect("notify::selected", lambda *_: refresh())

    def change():
        user = ui.dropdown_value(user_combo)
        shell = ui.dropdown_value(shell_combo)
        if not fn.is_root():
            ui.message(win, "Root required", "Changing another login shell needs root.")
            return
        rc, out = fn.run(["chsh", "-s", shell, user])
        if rc == 0:
            fn.log_success(f"login shell of {user} is now {shell}")
            win.notify(f"{user} now uses {shell} (from the next login)")
        else:
            fn.log_error(f"chsh failed: {out}")
            ui.message(win, "chsh failed", out or "unknown error")
        refresh()

    grid = ui.flow()
    psec = ui.section(box, "Shell packages")
    psec.append(grid)
    cards = [
        ui.PackageCard(win, "Zsh", "Powerful interactive shell, with autosuggestions, syntax highlighting "
                       "and extra completions.",
                       ["zsh", "zsh-autosuggestions", "zsh-syntax-highlighting", "zsh-completions"]),
        ui.PackageCard(win, "Fish", "Friendly shell with suggestions out of the box.", ["fish-shell"]),
        ui.PackageCard(win, "Bash completion", "Tab completion for many commands in bash.", ["bash-completion"]),
        ui.PackageCard(win, "Starship prompt", "Fast, informative prompt for any shell.", ["starship"]),
    ]
    for card in cards:
        grid.append(card.widget)

    csec = ui.section(box, "Starter configuration",
                      "Copies a sensible ~/.zshrc (history, completion, xbps aliases, plugins) for the selected "
                      "user. An existing file is backed up first.")
    rc_button = ui.button("Install ~/.zshrc", lambda: install_zshrc())
    rc_button.set_halign(Gtk.Align.END)
    csec.append(rc_button)

    def install_zshrc():
        user = ui.dropdown_value(user_combo)
        target = os.path.join(fn.user_home(user), ".zshrc")

        def go():
            try:
                if os.path.exists(target):
                    shutil.copy2(target, target + ".vtt.bak")
                    fn.log_info(f"backup: {target}.vtt.bak")
                shutil.copy(os.path.join(fn.DATA_DIR, "zshrc"), target)
                fn.chown_to_user(target, user)
                fn.log_success(f"installed {target}")
                win.notify(f"Installed {target}")
            except OSError as err:
                ui.message(win, "Could not write", str(err))
        ui.confirm(win, "Install ~/.zshrc", f"Write {target}?" + (
            f"\n\nThe existing file is saved as {target}.vtt.bak." if os.path.exists(target) else ""), go)

    def refresh():
        fn.invalidate_pkg_cache()
        user = ui.dropdown_value(user_combo)
        shell = login_shell(user)
        current.set_text(shell or "?")
        ui.dropdown_set_items(shell_combo, valid_shells(), shell)
        for card in cards:
            card.refresh()

    outer.vtt_refresh = refresh
    refresh()
    return outer
