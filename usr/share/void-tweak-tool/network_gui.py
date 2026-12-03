# ============================================================
# Void Linux Tweak Tool - Network page
# ============================================================
"""Pick one network manager, firewall, current DNS."""

from gi.repository import Gtk

import functions as fn
import runner
import services
import ui

# id, title, packages, services, description, extra lines
MANAGERS = [
    ("NetworkManager", "NetworkManager", ["NetworkManager", "network-manager-applet"], ["dbus", "NetworkManager"],
     "Wired, Wi-Fi, VPN and mobile broadband with a tray applet. Best for laptops and desktops.", []),
    ("dhcpcd", "dhcpcd + wpa_supplicant", ["dhcpcd", "wpa_supplicant"], ["dhcpcd", "wpa_supplicant"],
     "The minimal Void default. Wi-Fi networks go in /etc/wpa_supplicant/wpa_supplicant.conf.", []),
    ("iwd", "iwd", ["iwd", "openresolv"], ["dbus", "iwd"],
     "Intel's modern Wi-Fi daemon with built-in DHCP. Use iwctl to connect.",
     ["mkdir -p /etc/iwd",
      "grep -q EnableNetworkConfiguration /etc/iwd/main.conf 2>/dev/null || "
      "printf '[General]\\nEnableNetworkConfiguration=true\\n\\n[Network]\\nNameResolvingService=resolvconf\\n'"
      " >> /etc/iwd/main.conf"]),
    ("connmand", "ConnMan", ["connman", "connman-gtk"], ["dbus", "connmand"],
     "Light connection manager, popular on small systems.", []),
]


def switch_steps(manager_id):
    """Enable one manager and disable the others (they fight over interfaces)."""
    _mid, title, packages, svcs, _desc, extra = next(m for m in MANAGERS if m[0] == manager_id)
    steps = [(f"Install {' '.join(packages)}", [fn.xi(packages)])]
    if extra:
        steps.append(("Configure", extra))
    others = [s for s in services.NETWORK_SERVICES if s not in svcs and fn.service_enabled(s)]
    for service in others:
        steps.append((f"Disable {service}", fn.sv_disable_cmd(service)))
    for service in svcs:
        steps.append((f"Enable {service}", fn.sv_enable_cmd(service)))
    if manager_id == "NetworkManager":
        user = fn.sudo_username
        steps.append((f"Let {user} manage connections (group network)",
                      [f"usermod -aG network {fn.shell_quote(user)}"]))
    steps.append(("Done", [f"echo '{title} is active. Log out and back in for group changes.'"]))
    return steps


def active_manager():
    """id of the enabled manager, if exactly one is recognisable."""
    for mid, *_rest in MANAGERS:
        if fn.service_enabled(mid):  # the id is the manager's main service
            return mid
    return None


def firewall_status():
    """'active', 'inactive' or 'not installed'."""
    if not fn.is_installed("ufw"):
        return "not installed"
    out = fn.output(["ufw", "status"])
    return "active" if "Status: active" in out else "inactive"


def build(win):
    """Build the Network page."""
    outer, box = ui.page("Network", "Use one network manager at a time; running two makes them fight over "
                                    "your network cards.")
    sec = ui.section(box, "Network manager",
                     "Switching briefly drops the connection while the old service stops.")
    rows = {}
    for mid, title, _packages, svcs, desc, _extra in MANAGERS:
        status = ui.pill()
        btn = ui.button("Use", lambda m=mid: runner.run_task(win, f"Use {m}", switch_steps(m),
                                                              on_done=lambda ok: refresh()))
        sec.append(ui.row(title, f"{desc}\nservices: {' '.join(svcs)}", status, btn))
        rows[mid] = (status, btn)

    fsec = ui.section(box, "Firewall (ufw)", "Blocks incoming connections, allows outgoing ones.")
    fw_status = ui.pill()
    fw_on = ui.button("Turn on", lambda: firewall(True), css="suggested-action")
    fw_off = ui.button("Turn off", lambda: firewall(False))
    fsec.append(ui.row("ufw", "Installs ufw and gufw, enables the ufw service and applies 'deny incoming'.",
                       fw_status, fw_off, fw_on))
    rules = ui.label("", css="vtt-mono vtt-dim", wrap=True, selectable=True)
    fsec.append(rules)

    dsec = ui.section(box, "Name servers (DNS)", "Current /etc/resolv.conf — managed by your network manager.")
    dns = ui.label("", css="vtt-mono", selectable=True, wrap=True)
    dsec.append(dns)

    isec = ui.section(box, "Interfaces")
    ifaces = ui.label("", css="vtt-mono", selectable=True, wrap=True)
    isec.append(ifaces)

    def firewall(enable):
        if enable:
            steps = [("Install ufw and gufw", [fn.xi(["ufw", "gufw"])]),
                     ("Default policy", ["ufw default deny incoming", "ufw default allow outgoing"]),
                     ("Enable the ufw service", fn.sv_enable_cmd("ufw")),
                     ("Activate", ["ufw --force enable", "ufw status verbose"])]
        else:
            steps = [("Deactivate", ["ufw disable"]), ("Disable the ufw service", fn.sv_disable_cmd("ufw"))]
        runner.run_task(win, "Firewall " + ("on" if enable else "off"), steps, on_done=lambda ok: refresh(),
                        destructive=not enable)

    def refresh():
        fn.invalidate_pkg_cache()
        current = active_manager()
        for mid, (status, btn) in rows.items():
            pkg = next(m[2][0] for m in MANAGERS if m[0] == mid)
            if fn.service_enabled(mid):
                ui.set_pill(status, "active" if mid == current else "enabled", "ok")
            elif fn.is_installed(pkg):
                ui.set_pill(status, "installed", "warn")
            else:
                ui.set_pill(status, "not installed", "off")
            btn.set_sensitive(mid != current)
        def collect():
            state = firewall_status()
            return (state, fn.output(["ufw", "status", "numbered"]) if state == "active" else "",
                    fn.output(["ip", "-brief", "address"]) or "ip not available")

        def show(data):
            if not data:
                return
            state, rule_text, iface_text = data
            ui.set_pill(fw_status, state, {"active": "ok", "inactive": "warn"}.get(state, "off"))
            fw_on.set_sensitive(state != "active")
            fw_off.set_sensitive(state == "active")
            rules.set_text(rule_text)
            ifaces.set_text(iface_text)
        dns.set_text("\n".join(x for x in fn.read_lines("/etc/resolv.conf") if x and not x.startswith("#"))
                     or "empty")
        ui.async_call(collect, show)

    outer.vtt_refresh = refresh
    refresh()
    rules.set_halign(Gtk.Align.FILL)
    return outer
