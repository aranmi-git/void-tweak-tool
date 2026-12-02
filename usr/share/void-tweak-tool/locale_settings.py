# ============================================================
# Void Linux Tweak Tool - locale, keyboard, time (logic)
# ============================================================
"""glibc locales, LANG, console keymap, X11 layout, timezone, hardware clock, hostname."""

import os
import re

import functions as fn

LIBC_LOCALES = "/etc/default/libc-locales"
LOCALE_CONF = "/etc/locale.conf"
RC_CONF = "/etc/rc.conf"
XKB_CONF = "/etc/X11/xorg.conf.d/00-keyboard.conf"


def libc_locales():
    """[(locale_line, enabled)] from /etc/default/libc-locales, e.g. ('en_US.UTF-8 UTF-8', True)."""
    result = []
    for line in fn.read_lines(LIBC_LOCALES):
        match = re.match(r"^\s*(#?)\s*([A-Za-z]{2,3}_[A-Za-z]{2}\S*\s+\S+)\s*$", line)
        if match:
            result.append((match.group(2), match.group(1) == ""))
    return result


def enabled_locales():
    """Locale names (first column) that are generated."""
    return [entry.split()[0] for entry, on in libc_locales() if on]


def set_libc_locales_text(text, wanted):
    """Return libc-locales text with exactly the `wanted` locale lines enabled."""
    out = []
    for line in text.splitlines():
        match = re.match(r"^\s*(#?)\s*([A-Za-z]{2,3}_[A-Za-z]{2}\S*\s+\S+)\s*$", line)
        if match:
            entry = match.group(2)
            out.append(entry if entry.split()[0] in wanted else "#" + entry)
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def locale_steps(wanted):
    """Write libc-locales and regenerate."""
    fn.write_file(LIBC_LOCALES, set_libc_locales_text(fn.read_file(LIBC_LOCALES), set(wanted)))
    return [("Generate locales", ["xbps-reconfigure -f glibc-locales"])]


def current_lang():
    """LANG from /etc/locale.conf."""
    return fn.get_kv(LOCALE_CONF, "LANG") or ""


def set_lang(lang):
    """Write LANG to /etc/locale.conf (LC_COLLATE=C stays as Void ships it)."""
    fn.set_kv(LOCALE_CONF, "LANG", lang, quote=False)


def console_keymaps():
    """Names of console keymaps."""
    names = set()
    for _dirpath, _dirs, files in os.walk(fn.p("/usr/share/kbd/keymaps")):
        for name in files:
            if name.endswith((".map.gz", ".map")):
                names.add(name.replace(".gz", "")[:-4])
    return sorted(names)


def current_keymap():
    """KEYMAP from rc.conf."""
    return fn.get_kv(RC_CONF, "KEYMAP") or "us"


def set_keymap(keymap):
    """Write KEYMAP to rc.conf and load it now."""
    fn.set_kv(RC_CONF, "KEYMAP", keymap)
    fn.run(["loadkeys", keymap])


def x11_layout():
    """XkbLayout from the xorg.conf.d keyboard file."""
    match = re.search(r'Option\s+"XkbLayout"\s+"([^"]*)"', fn.read_file(XKB_CONF))
    return match.group(1) if match else ""


def set_x11_layout(layout, variant=""):
    """Write a system-wide X11 keyboard layout (used by X11 desktops and display managers)."""
    lines = ['# written by Void Linux Tweak Tool', 'Section "InputClass"', '    Identifier "system-keyboard"',
             '    MatchIsKeyboard "on"', f'    Option "XkbLayout" "{layout}"']
    if variant:
        lines.append(f'    Option "XkbVariant" "{variant}"')
    lines.append("EndSection")
    fn.write_file(XKB_CONF, "\n".join(lines) + "\n")


def x11_layouts():
    """Layout codes from xkeyboard-config."""
    text = fn.read_file("/usr/share/X11/xkb/rules/base.lst")
    layouts, active = [], False
    for line in text.splitlines():
        if line.startswith("! layout"):
            active = True
            continue
        if line.startswith("!"):
            active = False
        if active and line.strip():
            layouts.append(line.split()[0])
    return layouts or ["us", "gb", "de", "fr", "es", "it", "nl", "be", "pt", "br", "ru", "pl", "se", "no", "dk"]


def timezones():
    """Timezone names."""
    zones = []
    for line in fn.read_lines("/usr/share/zoneinfo/zone1970.tab"):
        if line and not line.startswith("#"):
            parts = line.split("\t")
            if len(parts) >= 3:
                zones.append(parts[2])
    return sorted(set(zones + ["UTC"]))


def current_timezone():
    """Timezone from the /etc/localtime link (or rc.conf TIMEZONE)."""
    try:
        target = os.readlink(fn.p("/etc/localtime"))
        if "zoneinfo/" in target:
            return target.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return fn.get_kv(RC_CONF, "TIMEZONE") or "UTC"


def set_timezone(zone):
    """Point /etc/localtime at the zone, as the Void handbook recommends."""
    src = f"/usr/share/zoneinfo/{zone}"
    if not os.path.exists(fn.p(src)):
        raise ValueError(f"unknown timezone {zone}")
    link = fn.p("/etc/localtime")
    if os.path.lexists(link):
        os.remove(link)
    os.symlink(src, link)
    fn.log_success(f"/etc/localtime → {src}")


def hardware_clock():
    """'UTC' or 'localtime'."""
    return fn.get_kv(RC_CONF, "HARDWARECLOCK") or "UTC"


def set_hardware_clock(value):
    """HARDWARECLOCK in rc.conf (localtime only for dual boot with Windows)."""
    fn.set_kv(RC_CONF, "HARDWARECLOCK", value)


def hostname():
    """Contents of /etc/hostname."""
    return fn.read_file("/etc/hostname").strip() or os.uname().nodename


def set_hostname(name):
    """Write /etc/hostname and apply it."""
    if not re.match(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$", name):
        raise ValueError("A hostname uses letters, digits and '-' (max 63 characters).")
    fn.write_file("/etc/hostname", name + "\n")
    if fn.ROOT == "/":
        fn.run(["hostname", name])
