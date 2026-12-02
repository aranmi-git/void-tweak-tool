# ============================================================
# Void Linux Tweak Tool - performance (logic)
# ============================================================
"""zram, earlyoom, swappiness, power daemons and SSD trim."""

import re

import functions as fn

ZRAMEN_CONF = "/etc/sv/zramen/conf"
SYSCTL_FILE = "/etc/sysctl.d/99-void-tweak-tool.conf"
FSTRIM_CRON = "/etc/cron.weekly/fstrim"


def get_export(path, key):
    """Value of 'export KEY=value' (uncommented)."""
    for line in fn.read_lines(path):
        match = re.match(r"^\s*export\s+" + re.escape(key) + r"=(.*)$", line)
        if match:
            return match.group(1).strip().strip("'\"")
    return None


def set_export_text(text, key, value):
    """Set 'export KEY=value' in text, replacing a commented default."""
    lines = text.splitlines()
    pattern = re.compile(r"^\s*#?\s*export\s+" + re.escape(key) + r"=")
    for index, line in enumerate(lines):
        if pattern.match(line):
            lines[index] = f"export {key}={value}"
            break
    else:
        lines.append(f"export {key}={value}")
    return "\n".join(lines) + "\n"


def zram_state():
    """(installed, enabled, active_devices_text, size_percent, algorithm)."""
    swaps = [x for x in fn.read_lines("/proc/swaps") if "zram" in x]
    return (fn.is_installed("zramen"), fn.service_enabled("zramen"),
            ", ".join(x.split()[0] for x in swaps),
            get_export(ZRAMEN_CONF, "ZRAM_SIZE") or "25",
            get_export(ZRAMEN_CONF, "ZRAM_COMP_ALGORITHM") or "lz4")


def zram_steps(size, algorithm):
    """Install zramen, write its conf and (re)start it."""
    size = int(size)
    if algorithm not in ("zstd", "lz4", "lzo-rle", "lzo"):
        raise ValueError(algorithm)
    steps = [("Install zramen", [fn.xi("zramen")])]
    steps.append(("Configure /etc/sv/zramen/conf", [
        f"cp {ZRAMEN_CONF} {ZRAMEN_CONF}.vtt-$(date +%Y%m%d-%H%M%S).bak 2>/dev/null || true",
        f"grep -q 'export ZRAM_SIZE=' {ZRAMEN_CONF} && sed -i 's|^#\\?export ZRAM_SIZE=.*|export ZRAM_SIZE={size}|' "
        f"{ZRAMEN_CONF} || echo 'export ZRAM_SIZE={size}' >> {ZRAMEN_CONF}",
        f"grep -q 'export ZRAM_COMP_ALGORITHM=' {ZRAMEN_CONF} && sed -i "
        f"'s|^#\\?export ZRAM_COMP_ALGORITHM=.*|export ZRAM_COMP_ALGORITHM={algorithm}|' {ZRAMEN_CONF} || "
        f"echo 'export ZRAM_COMP_ALGORITHM={algorithm}' >> {ZRAMEN_CONF}",
        f"grep '^export' {ZRAMEN_CONF}",
    ]))
    if fn.service_enabled("zramen"):
        steps.append(("Restart zramen", ["sv restart zramen", "sleep 2", "cat /proc/swaps"]))
    else:
        steps.append(("Enable zramen", fn.sv_enable_cmd("zramen") + ["sleep 6", "cat /proc/swaps"]))
    return steps


def zram_disable_steps():
    """Stop zram swap."""
    return [("Disable zramen", fn.sv_disable_cmd("zramen") + ["sleep 3", "cat /proc/swaps"])]


def current_sysctl(key):
    """Live value from /proc/sys."""
    return fn.read_file("/proc/sys/" + key.replace(".", "/")).strip()


def sysctl_steps(values):
    """Write our sysctl.d file (applied at every boot by runit core-services) and apply it now."""
    body = "# written by Void Linux Tweak Tool\n" + "".join(f"{k} = {v}\n" for k, v in values.items())
    return [("Write " + SYSCTL_FILE, ["mkdir -p /etc/sysctl.d",
                                      f"cat > {SYSCTL_FILE} <<'VTT_EOF'\n{body}VTT_EOF"]),
            ("Apply now", [f"sysctl -p {SYSCTL_FILE}"])]


def power_state():
    """Which power daemon is enabled."""
    return {name: fn.service_enabled(name) for name in ("tlp", "power-profiles-daemon", "thermald")}


def power_steps(choice):
    """Use tlp or power-profiles-daemon (they conflict) or neither."""
    steps = []
    other = {"tlp": "power-profiles-daemon", "power-profiles-daemon": "tlp"}
    if choice in other:
        if fn.service_enabled(other[choice]):
            steps.append((f"Disable {other[choice]}", fn.sv_disable_cmd(other[choice])))
        pkgs = ["tlp", "tlp-rdw"] if choice == "tlp" else ["power-profiles-daemon"]
        steps.append((f"Install {' '.join(pkgs)}", [fn.xi(pkgs)]))
        steps.append((f"Enable {choice}", fn.sv_enable_cmd("dbus") + fn.sv_enable_cmd(choice)))
    else:
        for name in other:
            if fn.service_enabled(name):
                steps.append((f"Disable {name}", fn.sv_disable_cmd(name)))
    return steps


def fstrim_enabled():
    """True when our weekly trim job exists."""
    return bool(fn.read_file(FSTRIM_CRON))


def fstrim_steps(enable):
    """Weekly fstrim through cronie, as suggested in the Void handbook."""
    if not enable:
        return [("Remove weekly trim job", [f"rm -f {FSTRIM_CRON}"])]
    return [
        ("Install cronie", [fn.xi("cronie")]),
        ("Write " + FSTRIM_CRON, [
            "mkdir -p /etc/cron.weekly",
            f"printf '#!/bin/sh\\n# written by Void Linux Tweak Tool\\nfstrim --all --verbose\\n' > {FSTRIM_CRON}",
            f"chmod 755 {FSTRIM_CRON}",
        ]),
        ("Enable cronie", fn.sv_enable_cmd("cronie")),
        ("Trim once now", ["fstrim --all --verbose || true"]),
    ]
