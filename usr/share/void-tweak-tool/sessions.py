# ============================================================
# Void Linux Tweak Tool - login screen entries and desktop removal
# ============================================================
"""List, hide, restore and clean up the sessions a display manager shows, and remove whole desktops.

Session entries live in /usr/share/xsessions and /usr/share/wayland-sessions. Packages install most of them;
void-install.sh adds its own "(Void session)" entries named void-install-<id>.desktop. A hidden entry is backed up
under BACKUP_DIR; for package-owned entries an xbps noextract rule keeps updates from bringing it back.
"""

import glob
import os
import re
import shlex
import subprocess

import desktop_data
import functions as fn

KINDS = ("xsessions", "wayland-sessions")
BACKUP_DIR = "/var/lib/void-tweak-tool/sessions-removed"
NOEXTRACT_CONF = "/etc/xbps.d/90-void-tweak-tool-hidden-sessions.conf"
WRAPPERS = {"void-session", "dbus-run-session", "dbus-launch", "env", "sh", "bash", "exec", "--exit-with-session",
            "--sh-syntax", "-c", "dwm-session"}


def _read_desktop(path):
    values = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if line.startswith("[") and values:
                    break
                key, sep, value = line.strip().partition("=")
                if sep and key in ("Name", "Exec", "TryExec", "Comment") and key not in values:
                    values[key] = value.strip()
    except OSError:
        pass
    return values


def program_of(exec_line):
    """The real program a session starts, looking through void-session/dbus-run-session wrappers."""
    try:
        words = shlex.split(exec_line or "")
    except ValueError:
        words = (exec_line or "").split()
    words = [w for w in words if "=" not in w or w.startswith("/")]
    for word in words:
        name = os.path.basename(word)
        if name in WRAPPERS or word.startswith("-"):
            continue
        return word
    if words:
        return words[0]  # only a wrapper: dwm-session, void-session
    return ""


def _exists(program):
    if not program:
        return False
    if program.startswith("/"):
        return os.path.exists(fn.p(program))
    if fn.ROOT not in ("", "/"):
        return any(os.path.exists(fn.p(f"{d}/{program}")) for d in ("/usr/local/bin", "/usr/bin", "/bin"))
    return bool(fn.which(program))


def owners():
    """{path: package} for session files installed by packages."""
    result = {}
    if not fn.which("xbps-query"):
        return result
    for kind in KINDS:
        try:
            out = subprocess.run(["xbps-query", "-o", f"/usr/share/{kind}/*.desktop"], capture_output=True,
                                 text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        for line in out.splitlines():
            match = re.match(r"^(\S+): (/\S+\.desktop)", line)
            if match:
                result[match.group(2)] = fn.split_pkgver(match.group(1))[0]
    return result


def which_desktop(program):
    """DESKTOPS id whose session program this is, or None."""
    name = os.path.basename(program or "")
    for desktop_id, bins in desktop_data.SESSION_BINS.items():
        if name in bins:
            return desktop_id
    return None


def entries(owner_map=None):
    """Every login screen entry: dicts with path, file, kind, name, exec, program, owner, custom, broken, desktop."""
    owner_map = owners() if owner_map is None else owner_map
    found = []
    for kind in KINDS:
        for real in sorted(glob.glob(fn.p(f"/usr/share/{kind}/*.desktop"))):
            path = f"/usr/share/{kind}/{os.path.basename(real)}"
            values = _read_desktop(real)
            program = program_of(values.get("Exec", ""))
            wrapper = os.path.basename((shlex.split(values.get("Exec", "")) or [""])[0]) if values.get("Exec") else ""
            broken = not _exists(program) or (wrapper in ("void-session", "dwm-session")
                                              and not _exists(f"/usr/local/bin/{wrapper}"))
            try_exec = values.get("TryExec")
            if try_exec and not _exists(try_exec):
                broken = True
            name = os.path.basename(path)
            found.append({
                "path": path, "file": name, "kind": "Wayland" if kind.startswith("wayland") else "X11",
                "name": values.get("Name") or name[:-8], "exec": values.get("Exec", ""), "program": program,
                "owner": owner_map.get(path), "custom": name.startswith("void-install-"),
                "broken": broken, "desktop": which_desktop(program),
            })
    return found


def origin(item):
    """Who put the entry there, for display."""
    if item["owner"]:
        return f"from package {item['owner']}"
    if item["custom"]:
        return "added by void-install.sh"
    return "added by hand (no package owns it)"


def hidden():
    """Backed-up entries that can be restored: list of (kind_dir, file)."""
    result = []
    for kind in KINDS:
        for path in sorted(glob.glob(fn.p(f"{BACKUP_DIR}/{kind}/*.desktop"))):
            result.append((kind, os.path.basename(path)))
    return result


def hide_lines(item):
    """Shell lines that back up and remove one entry (package-owned ones stay away after updates)."""
    kind = os.path.basename(os.path.dirname(item["path"]))
    q = fn.shell_quote
    lines = [f"mkdir -p {BACKUP_DIR}/{kind}",
             f"cp -a {q(item['path'])} {BACKUP_DIR}/{kind}/",
             f"rm -f {q(item['path'])}"]
    if item.get("owner"):
        rule = f"noextract={item['path']}"
        lines += ["mkdir -p /etc/xbps.d", f"touch {NOEXTRACT_CONF}",
                  f"grep -qxF {q(rule)} {NOEXTRACT_CONF} || echo {q(rule)} >> {NOEXTRACT_CONF}"]
    lines.append("echo " + q(f"Removed {item['name']} ({item['file']}) from the login screen."))
    return lines


def restore_lines(kind, name):
    """Shell lines that put a hidden entry back."""
    q = fn.shell_quote
    path = f"/usr/share/{kind}/{name}"
    sed_expr = "\\|^noextract=" + path + "$|d"
    return [f"mkdir -p /usr/share/{kind}",
            f"cp -a {q(f'{BACKUP_DIR}/{kind}/{name}')} {q(path)}",
            f"rm -f {q(f'{BACKUP_DIR}/{kind}/{name}')}",
            f"[ -f {NOEXTRACT_CONF} ] && sed -i {q(sed_expr)} {NOEXTRACT_CONF} || true",
            "echo " + q(f"Restored {name}.")]


# ── Whole desktops ──

def installed_desktops():
    """DESKTOPS ids whose main package (or an alternative such as swayfx) is installed."""
    result = []
    for desktop_id, *_rest in desktop_data.DESKTOPS:
        mains = [desktop_data.main_package(desktop_id)] + desktop_data.ALT_MAIN.get(desktop_id, [])
        if any(fn.is_installed(x) for x in mains):
            result.append(desktop_id)
    return result


def removal_packages(desktop_id, installed_ids=None):
    """Installed packages to remove: this desktop's own, minus any another installed desktop also lists.

    The shared X11/Wayland/session bases are never removed here."""
    installed_ids = installed_desktops() if installed_ids is None else installed_ids
    keep = set()
    for other in installed_ids:
        if other != desktop_id:
            keep.update(desktop_data.own_packages(other))
    wanted = desktop_data.own_packages(desktop_id) + desktop_data.ALT_MAIN.get(desktop_id, [])
    return [x for x in dict.fromkeys(wanted) if x not in keep and fn.is_installed(x)]


def running_desktops():
    """DESKTOPS ids that are running right now (never remove the session you are in)."""
    current = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower().split(":")
    alias = {"kde": "plasma", "x-cinnamon": "cinnamon", "xfce": "xfce", "lxqt": "lxqt", "gnome": "gnome",
             "mate": "mate", "budgie:gnome": "budgie", "budgie": "budgie", "lxde": "lxde"}
    result = {alias.get(x, x) for x in current if x}
    try:
        comms = subprocess.run(["ps", "-eo", "comm="], capture_output=True, text=True, timeout=10).stdout.split()
    except (OSError, subprocess.SubprocessError):
        comms = []
    for desktop_id, bins in desktop_data.SESSION_BINS.items():
        if any(b[:15] in comms for b in bins):
            result.add(desktop_id)
    return {x for x in result if x in desktop_data.SESSION_BINS}


def remove_desktop_steps(desktop_id, all_entries=None, installed_ids=None):
    """Task steps that remove a desktop's packages and its leftover login entries."""
    title = desktop_data.entry(desktop_id)[1]
    packages = removal_packages(desktop_id, installed_ids)
    all_entries = entries() if all_entries is None else all_entries
    steps = []
    if packages:
        steps.append((f"Remove {title} packages", [fn.xr(packages)]))
    leftovers = [e for e in all_entries if e["desktop"] == desktop_id and not e["owner"]]
    for item in leftovers:
        steps.append((f"Remove login entry {item['name']}", hide_lines(item)))
    done = f"{title} removed. Shared programs other desktops use were kept."
    steps.append(("Done", ["echo " + fn.shell_quote(done)]))
    return steps
