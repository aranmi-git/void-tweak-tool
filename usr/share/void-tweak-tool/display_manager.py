# ============================================================
# Void Linux Tweak Tool - display managers (logic)
# ============================================================
"""Install, switch and configure display managers safely under runit.

Two runit facts drive this module:
  * linking a service into /var/service starts it within seconds, so a new
    display manager is linked with a temporary 'down' file (no second login
    screen pops up on top of the session);
  * unlinking a running display manager kills it — and the session with it —
    so the old one is unlinked from /etc/rc.local on the next boot instead.
"""

import glob
import os

import functions as fn

# service name -> (title, packages, description)
DMS = {
    "lightdm": ("LightDM", ["lightdm", "lightdm-gtk-greeter"], "Light and flexible. Good for Xfce, MATE and WMs."),
    "sddm": ("SDDM", ["sddm"], "The KDE login screen. Good for Plasma and LXQt."),
    "gdm": ("GDM", ["gdm"], "The GNOME login screen."),
    "lxdm": ("LXDM", ["lxdm"], "Very small login screen from LXDE."),
    "greetd": ("greetd + tuigreet", ["greetd", "tuigreet"], "Minimal text greeter; ideal for Wayland compositors."),
    "emptty": ("emptty", ["emptty"], "Login in a tty, no graphics needed."),
}

GREETD_CONFIG = """# written by Void Linux Tweak Tool
[terminal]
# vt 7 leaves tty1 to agetty
vt = 7

[default_session]
command = "tuigreet --time --remember --remember-session --asterisks"
user = "_greeter"
"""


def states():
    """{service: (installed, enabled, running)}."""
    result = {}
    for service, (_title, packages, _desc) in DMS.items():
        installed = fn.is_installed(packages[0])
        enabled = fn.service_enabled(service)
        running = enabled and fn.service_status(service)[0] == "run"
        result[service] = (installed, enabled, running)
    return result


def set_default_steps(target):
    """Steps to make target the only enabled display manager."""
    title, packages, _desc = DMS[target]
    current = states()
    steps = []
    missing = [p for p in packages if not fn.is_installed(p)]
    if missing:
        steps.append((f"Install {' '.join(missing)}", [fn.xi(missing)]))
    if target == "greetd":
        steps.append(("Configure greetd to use tuigreet on vt7", [
            "[ -f /etc/greetd/config.toml ] && cp /etc/greetd/config.toml "
            "/etc/greetd/config.toml.vtt-$(date +%Y%m%d-%H%M%S).bak",
            f"cat > /etc/greetd/config.toml <<'VTT_EOF'\n{GREETD_CONFIG}VTT_EOF",
        ]))
    steps.append(("Make sure dbus is enabled", fn.sv_enable_cmd("dbus")))
    later = []
    for service, (_inst, enabled, running) in current.items():
        if service == target or not enabled:
            continue
        if running:
            later.append(f"rm -f {fn.BOOT_RUNSVDIR}/{service}")
        else:
            steps.append((f"Disable {service} (not running)", fn.sv_disable_cmd(service)))
    if later:
        steps.append(("Disable the running display manager at the next boot (doing it now would end "
                      "your session)", fn.boot_action_shell("display-manager", later)))
    if not current[target][1]:
        steps.append((f"Enable {target} without starting it now", fn.sv_enable_cmd(target, start=False)))
    steps.append(("Done", [f"echo '{title} will greet you after the next reboot.'"]))
    return steps


def disable_steps(service):
    """Stop using a display manager (boot to a tty login)."""
    if states()[service][2]:
        return [(f"Disable {service} at the next boot", fn.boot_action_shell(
            "display-manager", [f"rm -f {fn.BOOT_RUNSVDIR}/{service}"]))]
    return [(f"Disable {service}", fn.sv_disable_cmd(service))]


def sessions():
    """Session ids (desktop file names) usable for autologin."""
    ids = []
    for kind in ("xsessions", "wayland-sessions"):
        for path in sorted(glob.glob(fn.p(f"/usr/share/{kind}/*.desktop"))):
            ids.append(os.path.basename(path)[:-8])
    return ids


# ── Autologin ──

SDDM_AUTOLOGIN = "/etc/sddm.conf.d/90-void-tweak-tool-autologin.conf"
LIGHTDM_CONF = "/etc/lightdm/lightdm.conf"
GDM_CONF = "/etc/gdm/custom.conf"


def autologin_state(service):
    """(user, session) currently configured for autologin, or (None, None)."""
    if service == "sddm":
        return fn.ini_get(SDDM_AUTOLOGIN, "Autologin", "User"), fn.ini_get(SDDM_AUTOLOGIN, "Autologin", "Session")
    if service == "lightdm":
        return (fn.ini_get(LIGHTDM_CONF, "Seat:*", "autologin-user"),
                fn.ini_get(LIGHTDM_CONF, "Seat:*", "autologin-session"))
    if service == "gdm":
        if (fn.ini_get(GDM_CONF, "daemon", "AutomaticLoginEnable") or "").lower() == "true":
            return fn.ini_get(GDM_CONF, "daemon", "AutomaticLogin"), None
    return None, None


def set_autologin(service, user, session):
    """Turn autologin on (user set) or off (user None). Returns a message."""
    if service == "sddm":
        if user:
            body = f"# written by Void Linux Tweak Tool\n[Autologin]\nUser={user}\nSession={session}\nRelogin=false\n"
            fn.write_file(SDDM_AUTOLOGIN, body)
        else:
            try:
                os.remove(fn.p(SDDM_AUTOLOGIN))
                fn.log_success(f"removed {SDDM_AUTOLOGIN}")
            except OSError:
                pass
    elif service == "lightdm":
        if user:
            # many PAM setups only allow autologin for members of the 'autologin' group
            if not fn.group_exists("autologin"):
                fn.run(["groupadd", "-r", "autologin"])
            fn.run(["usermod", "-aG", "autologin", user])
        fn.ini_set(LIGHTDM_CONF, "Seat:*", "autologin-user", user)
        fn.ini_set(LIGHTDM_CONF, "Seat:*", "autologin-session", session if user else None)
    elif service == "gdm":
        fn.ini_set(GDM_CONF, "daemon", "AutomaticLoginEnable", "True" if user else None)
        fn.ini_set(GDM_CONF, "daemon", "AutomaticLogin", user)
    else:
        return f"Autologin is not supported for {service} here."
    return f"Autologin {'enabled for ' + user if user else 'disabled'} ({service})."
