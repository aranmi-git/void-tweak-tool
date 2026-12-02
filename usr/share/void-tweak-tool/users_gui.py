# ============================================================
# Void Linux Tweak Tool - Users & groups page
# ============================================================
"""Group membership, sudo/doas for wheel, new users."""

import re

from gi.repository import Gtk

import functions as fn
import runner
import ui

GROUPS = [
    ("wheel", "Administrator: may use sudo / doas"),
    ("audio", "Direct access to sound devices"),
    ("video", "Graphics devices and backlight"),
    ("input", "Input devices (some games and remappers)"),
    ("network", "Manage connections with NetworkManager"),
    ("bluetooth", "Pair and use Bluetooth devices"),
    ("lp", "Printers"),
    ("scanner", "Scanners"),
    ("storage", "Removable storage"),
    ("optical", "CD / DVD drives"),
    ("plugdev", "Pluggable devices"),
    ("kvm", "Hardware virtualisation (QEMU)"),
    ("libvirt", "Manage virtual machines with libvirt"),
    ("docker", "Run Docker without sudo (root-equivalent!)"),
    ("socklog", "Read system logs"),
    ("_seatd", "Use seatd for Wayland compositors"),
    ("xbuilder", "Build packages with xbps-src"),
    ("dialout", "Serial ports (Arduino, modems)"),
]
SUDOERS_DROPIN = "/etc/sudoers.d/10-void-tweak-tool-wheel"
DOAS_CONF = "/etc/doas.conf"
NAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def wheel_sudo_enabled():
    """True when an uncommented %wheel rule exists in sudoers or sudoers.d."""
    files = ["/etc/sudoers"] + fn.sys_glob("/etc/sudoers.d/*")
    for path in files:
        for line in fn.read_lines(path):
            if re.match(r"^\s*%wheel\s+ALL\s*=", line):
                return True
    return False


def doas_wheel_enabled():
    """True when doas.conf permits :wheel."""
    return any(re.match(r"^\s*permit\b.*:wheel", x) for x in fn.read_lines(DOAS_CONF))


def build(win):
    """Build the Users & groups page."""
    outer, box = ui.page("Users & groups", "Group membership decides what a user may do. Changes apply at the "
                                           "next login.")
    sec = ui.section(box, "Groups")
    users = fn.list_human_users() or [fn.sudo_username]
    user_combo = ui.dropdown(users, fn.sudo_username)
    sec.append(ui.row("User", "", user_combo))
    flow = Gtk.FlowBox()
    flow.set_selection_mode(Gtk.SelectionMode.NONE)
    flow.set_max_children_per_line(3)
    flow.set_min_children_per_line(1)
    sec.append(flow)
    checks = {}
    for group, desc in GROUPS:
        check = Gtk.CheckButton(label=group)
        check.set_tooltip_text(desc)
        item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        item.append(check)
        item.append(ui.label(desc, css="vtt-dim", wrap=True))
        item.set_margin_bottom(6)
        flow.append(item)
        checks[group] = check
    apply_btn = ui.button("Apply group changes", lambda: apply_groups(), css="suggested-action")
    apply_btn.set_halign(Gtk.Align.END)
    sec.append(apply_btn)
    user_combo.connect("notify::selected", lambda *_: refresh())

    def apply_groups():
        user = ui.dropdown_value(user_combo)
        have = set(fn.user_groups(user))
        add = [g for g, c in checks.items() if c.get_active() and g not in have and c.get_sensitive()]
        remove = [g for g, c in checks.items() if not c.get_active() and g in have]
        if not add and not remove:
            win.notify("Nothing changed")
            return
        if user == fn.sudo_username and "wheel" in remove:
            ui.confirm(win, "Remove yourself from wheel?",
                       "You will lose sudo/doas rights, and may not be able to start this tool again.",
                       lambda: run(user, add, remove), destructive=True, yes_label="Remove anyway")
            return
        run(user, add, remove)

    def run(user, add, remove):
        q = fn.shell_quote(user)
        steps = []
        if add:
            steps.append((f"Add {user} to {', '.join(add)}", [f"usermod -aG {','.join(add)} {q}"]))
        for group in remove:
            steps.append((f"Remove {user} from {group}", [f"gpasswd -d {q} {group}"]))
        steps.append(("Result", [f"id {q}"]))
        runner.run_task(win, f"Groups of {user}", steps, on_done=lambda ok: refresh())

    asec = ui.section(box, "Administrator rights", "Members of group wheel get admin rights through sudo or doas.")
    sudo_status = ui.pill()
    doas_status = ui.pill()
    asec.append(ui.row("sudo for wheel", f"Adds {SUDOERS_DROPIN} (checked with visudo before it is used).",
                       sudo_status, ui.button("Enable", lambda: enable_sudo())))
    asec.append(ui.row("doas for wheel", "Installs opendoas and permits :wheel in /etc/doas.conf.",
                       doas_status, ui.button("Enable", lambda: enable_doas())))

    def enable_sudo():
        rule = "%wheel ALL=(ALL:ALL) ALL"
        runner.run_task(win, "sudo for wheel", [
            ("Write and verify the sudoers drop-in", [
                "tmp=$(mktemp)",
                f"printf '# written by Void Linux Tweak Tool\\n{rule}\\n' > \"$tmp\"",
                "visudo -cf \"$tmp\"",
                f"install -m 0440 \"$tmp\" {SUDOERS_DROPIN}",
                "rm -f \"$tmp\"",
            ])], on_done=lambda ok: refresh())

    def enable_doas():
        runner.run_task(win, "doas for wheel", [
            ("Install opendoas", [fn.xi("opendoas")]),
            ("Permit wheel", [
                f"grep -q '^permit.*:wheel' {DOAS_CONF} 2>/dev/null || echo 'permit persist :wheel' >> {DOAS_CONF}",
                f"chmod 0400 {DOAS_CONF}", f"doas -C {DOAS_CONF} && echo 'doas.conf is valid'",
            ])], on_done=lambda ok: refresh())

    nsec = ui.section(box, "New user")
    name_entry = ui.entry("", "login name")
    pw1 = Gtk.PasswordEntry()
    pw1.set_show_peek_icon(True)
    pw2 = Gtk.PasswordEntry()
    pw2.set_show_peek_icon(True)
    admin = Gtk.CheckButton(label="Administrator (wheel)")
    admin.set_active(True)
    nsec.append(ui.row("Name", "", name_entry))
    nsec.append(ui.row("Password", "", pw1))
    nsec.append(ui.row("Repeat password", "", pw2))
    nsec.append(admin)
    add_btn = ui.button("Create user", lambda: create_user(), css="suggested-action")
    add_btn.set_halign(Gtk.Align.END)
    nsec.append(add_btn)

    def create_user():
        name = name_entry.get_text().strip()
        if not NAME_RE.match(name):
            ui.message(win, "Invalid name", "Use lowercase letters, digits, '-' and '_' (start with a letter).")
            return
        if pw1.get_text() != pw2.get_text() or len(pw1.get_text()) < 1:
            ui.message(win, "Passwords", "The passwords are empty or do not match.")
            return
        if not fn.is_root():
            ui.message(win, "Root required", "Creating users needs root.")
            return
        groups = [g for g in ("audio", "video", "input", "network", "storage", "optical", "lp", "scanner")
                  + (("wheel",) if admin.get_active() else ()) if fn.group_exists(g)]
        rc, out = fn.run(["useradd", "-m", "-G", ",".join(groups), "-s", "/bin/bash", name])
        if rc != 0:
            ui.message(win, "useradd failed", out or "unknown error")
            return
        # the password goes through stdin, never through the command line or a script file
        rc, out = fn.run(["chpasswd"], input_text=f"{name}:{pw1.get_text()}\n")
        pw1.set_text("")
        pw2.set_text("")
        if rc != 0:
            ui.message(win, "chpasswd failed", out or "unknown error")
        fn.log_success(f"created user {name} (groups {','.join(groups)})")
        win.notify(f"User {name} created")
        ui.dropdown_set_items(user_combo, fn.list_human_users(), name)

    def refresh():
        user = ui.dropdown_value(user_combo)
        have = set(fn.user_groups(user))
        for group, check in checks.items():
            exists = fn.group_exists(group)
            check.set_sensitive(exists)
            check.set_active(group in have)
            check.set_label(group if exists else f"{group} (not on this system)")
        ui.set_pill(sudo_status, "enabled" if wheel_sudo_enabled() else "off",
                    "ok" if wheel_sudo_enabled() else "off")
        ui.set_pill(doas_status, "enabled" if doas_wheel_enabled() else "off",
                    "ok" if doas_wheel_enabled() else "off")

    outer.vtt_refresh = refresh
    refresh()
    return outer
