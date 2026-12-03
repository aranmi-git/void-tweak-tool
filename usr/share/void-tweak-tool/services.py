# ============================================================
# Void Linux Tweak Tool - runit services (logic)
# ============================================================
"""Service listing and ready-made setups for common Void services."""

import re

import functions as fn

DISPLAY_MANAGERS = ["sddm", "lightdm", "gdm", "lxdm", "emptty", "greetd"]
NETWORK_SERVICES = ["NetworkManager", "dhcpcd", "wpa_supplicant", "iwd", "connmand"]

# Disabling these cuts the floor from under a running desktop: ask first.
CRITICAL = {"dbus", "udevd", "elogind", "polkitd", "seatd", *DISPLAY_MANAGERS, *NETWORK_SERVICES}

DESCRIPTIONS = {
    "acpid": "ACPI events (power button, lid)",
    "agetty-tty1": "Login prompt on tty1",
    "alsa": "Restores ALSA mixer levels",
    "avahi-daemon": "mDNS / zeroconf discovery",
    "bluetoothd": "Bluetooth",
    "chronyd": "Time synchronisation (chrony)",
    "connmand": "ConnMan network manager",
    "cronie": "Scheduled jobs (cron)",
    "cupsd": "Printing (CUPS)",
    "dbus": "System message bus — needed by most desktops",
    "dhcpcd": "DHCP client for wired/wireless",
    "earlyoom": "Kills runaway processes before the system freezes",
    "elogind": "Seat and session management (logind)",
    "iwd": "iNet wireless daemon",
    "lightdm": "LightDM display manager",
    "NetworkManager": "NetworkManager",
    "nanoklogd": "Kernel log to socklog",
    "ntpd": "Time synchronisation (OpenNTPD)",
    "openntpd": "Time synchronisation (OpenNTPD)",
    "polkitd": "Authorisation for graphical admin tools",
    "power-profiles-daemon": "Power profiles (balanced / performance / saver)",
    "sddm": "SDDM display manager",
    "gdm": "GNOME display manager",
    "seatd": "Seat management for wlroots compositors",
    "socklog-unix": "System logger (syslog)",
    "sshd": "OpenSSH server",
    "thermald": "Intel thermal daemon",
    "tlp": "Laptop power saving",
    "udevd": "Device manager — never disable",
    "ufw": "Uncomplicated firewall",
    "wpa_supplicant": "Wi-Fi authentication",
    "zramen": "Compressed swap in RAM (zram)",
}


def parse_sv_status(line):
    """'run: sshd: (pid 123) 456s; run: log: …' -> (state, pid, seconds)."""
    match = re.match(r"^(\w+): [^:]+: (?:\(pid (\d+)\) )?(\d+)s", line or "")
    if not match:
        return (line.split(":", 1)[0] if line else "off"), None, None
    return match.group(1), match.group(2), int(match.group(3))


def all_service_rows():
    """[(name, enabled, state, detail)] for /etc/sv, enabled first."""
    rows = []
    enabled = set(fn.enabled_services())
    states = fn.all_service_states()
    for name in fn.available_services():
        state, raw = states.get(name, ("fail", "")) if name in enabled else ("off", "")
        _word, pid, secs = parse_sv_status(raw)
        detail = ""
        if pid:
            detail = f"pid {pid}, up {format_seconds(secs)}"
        elif secs is not None:
            detail = f"{state} for {format_seconds(secs)}"
        rows.append((name, name in enabled, state, detail))
    rows.sort(key=lambda r: (not r[1], r[0].lower()))
    return rows


def format_seconds(secs):
    """456 -> '7m 36s'."""
    if secs is None:
        return "?"
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins, sec = divmod(rem, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {mins}m"
    return f"{mins}m {sec}s"


def pipewire_lines():
    """System-wide PipeWire setup from the Void handbook."""
    return [
        "mkdir -p /etc/pipewire/pipewire.conf.d /etc/alsa/conf.d /etc/xdg/autostart",
        "ln -sf /usr/share/examples/wireplumber/10-wireplumber.conf /etc/pipewire/pipewire.conf.d/",
        "ln -sf /usr/share/examples/pipewire/20-pipewire-pulse.conf /etc/pipewire/pipewire.conf.d/",
        "ln -sf /usr/share/alsa/alsa.conf.d/50-pipewire.conf /etc/alsa/conf.d/",
        "ln -sf /usr/share/alsa/alsa.conf.d/99-pipewire-default.conf /etc/alsa/conf.d/",
        "ln -sf /usr/share/applications/pipewire.desktop /etc/xdg/autostart/",
        "echo 'PipeWire starts with your next login (XDG autostart). Window managers without autostart:'",
        "echo '  add \"pipewire &\" to your WM startup file.'",
    ]


def quick_setups():
    """Ready-made service bundles: dicts with title, description, packages, services, groups, lines."""
    user = fn.sudo_username
    setups = [
        {
            "title": "Desktop session basics",
            "description": "D-Bus, elogind and polkit. Almost every desktop and graphical admin tool needs these.",
            "packages": ["dbus", "elogind", "polkit"],
            "services": ["dbus", "polkitd"],
            "groups": [],
        },
        {
            "title": "Audio (PipeWire)",
            "description": "PipeWire with WirePlumber, the PulseAudio and ALSA bridges, set up as the Void "
                           "handbook describes. Replaces PulseAudio.",
            "packages": ["pipewire", "alsa-pipewire", "pulseaudio-utils", "pavucontrol"],
            "services": [],
            "groups": ["audio"],
            "pre": ["xbps-remove -y pulseaudio"] if fn.is_installed("pulseaudio") else [],
            "lines": pipewire_lines(),
        },
        {
            "title": "Bluetooth",
            "description": "BlueZ with the Blueman applet and PipeWire Bluetooth audio.",
            "packages": ["bluez", "blueman", "libspa-bluetooth"],
            "services": ["dbus", "bluetoothd"],
            "groups": ["bluetooth"],
        },
        {
            "title": "Printing (CUPS)",
            "description": "CUPS with filters and the printer configuration tool.",
            "packages": ["cups", "cups-filters", "system-config-printer"],
            "services": ["cupsd"],
            "groups": ["lp"],
        },
        {
            "title": "Time synchronisation",
            "description": "chrony keeps the clock right.",
            "packages": ["chrony"],
            "services": ["chronyd"],
            "groups": [],
        },
        {
            "title": "Scheduled jobs (cron)",
            "description": "cronie runs /etc/cron.daily, weekly and user crontabs.",
            "packages": ["cronie"],
            "services": ["cronie"],
            "groups": [],
        },
        {
            "title": "SSH server",
            "description": "OpenSSH server so you can log in to this machine remotely.",
            "packages": ["openssh"],
            "services": ["sshd"],
            "groups": [],
        },
        {
            "title": "Network discovery (Avahi)",
            "description": "Find printers and shares on the local network (.local names).",
            "packages": ["avahi", "nss-mdns"],
            "services": ["dbus", "avahi-daemon"],
            "groups": [],
        },
    ]
    for setup in setups:
        setup["user"] = user
    return setups


def setup_steps(setup):
    """Task steps for a quick setup."""
    steps = []
    if setup.get("pre"):
        steps.append(("Remove conflicting packages", setup["pre"]))
    steps.append((f"Install {', '.join(setup['packages'])}", [fn.xi(setup["packages"])]))
    if setup.get("lines"):
        steps.append(("Configure", setup["lines"]))
    for group in setup["groups"]:
        user = fn.shell_quote(setup["user"])
        steps.append((f"Add {setup['user']} to group {group}",
                      [f"getent group {group} >/dev/null && usermod -aG {group} {user} || true"]))
    for service in setup["services"]:
        steps.append((f"Enable service {service}", fn.sv_enable_cmd(service)))
    return steps


def setup_state(setup):
    """'ok', 'warn' or 'off' plus text."""
    have = fn.count_installed(setup["packages"])
    services_on = all(fn.service_enabled(s) for s in setup["services"])
    if have == len(setup["packages"]) and services_on:
        return "ok", "active"
    if have:
        return "warn", "partly set up"
    return "off", "not set up"
