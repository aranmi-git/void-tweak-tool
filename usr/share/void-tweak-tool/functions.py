# ============================================================
# Void Linux Tweak Tool - shared helpers
# Inspired by ArchLinux Tweak Tool (Erik Dubois, Brad Heffernan, Cameron Percival)
# ============================================================
"""General helpers: logging, system detection, files, xbps and runit queries."""

import datetime
import glob
import os
import pwd
import grp
import re
import shutil
import subprocess
import sys
import tempfile

VERSION = "1.3.0"
APP_NAME = "Void Linux Tweak Tool"
APP_ID = "org.voidtweaktool.VoidTweakTool"

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

# VTT_ROOT lets the tests and screenshots run against a fake Void file tree.
ROOT = os.environ.get("VTT_ROOT", "/")
DEBUG = False


def p(path):
    """Map an absolute system path onto ROOT."""
    if ROOT in ("", "/") or path.startswith(("/proc/", "/sys/", "/dev/")):
        return path
    return os.path.join(ROOT, path.lstrip("/"))


# ── Logging ─────────────────────────────────────────────────

_COLOR = sys.stdout.isatty()
_LOG_FILE = None


def _c(code, text):
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


def init_session_log():
    """Open /var/log/void-tweak-tool/session.log when running as root."""
    global _LOG_FILE
    if not is_root():
        return
    try:
        os.makedirs("/var/log/void-tweak-tool", exist_ok=True)
        _LOG_FILE = open("/var/log/void-tweak-tool/session.log", "a", encoding="utf-8")
        _write_log(f"\n===== session started {datetime.datetime.now():%Y-%m-%d %H:%M:%S} =====")
    except OSError:
        _LOG_FILE = None


def _write_log(text):
    if _LOG_FILE:
        try:
            _LOG_FILE.write(text + "\n")
            _LOG_FILE.flush()
        except OSError:
            pass


def _emit(prefix, color, message):
    print(_c(color, prefix) + " " + message, flush=True)
    _write_log(f"{prefix} {message}")


def log_section(message):
    """Print a section header."""
    _emit("━━━", "1;32", message)


def log_info(message):
    """Print an informational line."""
    _emit("[INFO]", "36", message)


def log_success(message):
    """Print a success line."""
    _emit("[ OK ]", "32", message)


def log_warn(message):
    """Print a warning line."""
    _emit("[WARN]", "33", message)


def log_error(message):
    """Print an error line."""
    _emit("[FAIL]", "31", message)


def log_debug(message):
    """Print only in --debug mode."""
    if DEBUG:
        _emit("[DBG ]", "35", message)


# ── Commands ────────────────────────────────────────────────

def run(cmd, timeout=30, input_text=None):
    """Run a command, return (returncode, stdout). Never raises."""
    log_debug("run: " + (cmd if isinstance(cmd, str) else " ".join(cmd)))
    try:
        res = subprocess.run(
            cmd,
            shell=isinstance(cmd, str),
            capture_output=True,
            text=True,
            timeout=timeout,
            input=input_text,
        )
        return res.returncode, res.stdout
    except (OSError, subprocess.SubprocessError) as err:
        log_debug(f"run failed: {err}")
        return 127, ""


def output(cmd, timeout=30):
    """Stdout of a command, stripped; empty string on failure."""
    rc, out = run(cmd, timeout=timeout)
    return out.strip() if rc == 0 else ""


def which(binary):
    """Path of binary or None."""
    return shutil.which(binary)


def is_root():
    """True when running with uid 0."""
    return os.geteuid() == 0


# ── Real user (we run as root through pkexec) ───────────────

def _detect_user():
    uid = os.environ.get("PKEXEC_UID")
    if uid and uid.isdigit():
        try:
            return pwd.getpwuid(int(uid)).pw_name
        except KeyError:
            pass
    for var in ("SUDO_USER", "DOAS_USER"):
        if os.environ.get(var):
            return os.environ[var]
    if not is_root():
        return pwd.getpwuid(os.getuid()).pw_name
    users = list_human_users()
    return users[0] if users else "root"


def list_human_users():
    """Login users with uid >= 1000 (excluding nobody)."""
    names = []
    try:
        with open(p("/etc/passwd"), encoding="utf-8") as handle:
            for line in handle:
                parts = line.strip().split(":")
                if len(parts) < 7 or not parts[2].isdigit():
                    continue
                if 1000 <= int(parts[2]) < 60000 and not parts[6].endswith(("nologin", "false")):
                    names.append(parts[0])
    except OSError:
        pass
    return names


def user_home(user):
    """Home directory of user."""
    try:
        return pwd.getpwnam(user).pw_dir
    except KeyError:
        return "/home/" + user


sudo_username = _detect_user()
home = user_home(sudo_username)


def chown_to_user(path, user=None):
    """Give a file written as root back to the real user."""
    user = user or sudo_username
    try:
        info = pwd.getpwnam(user)
        os.chown(path, info.pw_uid, info.pw_gid)
    except (KeyError, OSError):
        pass


# ── Files ───────────────────────────────────────────────────

def read_file(path, default=""):
    """Whole file contents (path is mapped onto ROOT)."""
    try:
        with open(p(path), encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return default


def read_lines(path):
    """File as list of lines without newlines."""
    return read_file(path).splitlines()


def backup_file(path):
    """Copy path to path.vtt-YYYYmmdd-HHMMSS.bak before we change it."""
    real = p(path)
    if not os.path.isfile(real):
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dst = f"{real}.vtt-{stamp}.bak"
    try:
        shutil.copy2(real, dst)
        log_info(f"backup: {path} → {dst}")
        return dst
    except OSError as err:
        log_warn(f"could not back up {path}: {err}")
        return None


def write_file(path, content, backup=True, mode=None):
    """Write a config file, backing up the previous version first."""
    real = p(path)
    if backup:
        backup_file(path)
    os.makedirs(os.path.dirname(real), exist_ok=True)
    with open(real, "w", encoding="utf-8") as handle:
        handle.write(content)
    if mode is not None:
        os.chmod(real, mode)
    log_success(f"wrote {path}")


def get_kv(path, key):
    """Value of KEY=value in a shell-style file (uncommented), or None."""
    pattern = re.compile(r"^\s*" + re.escape(key) + r"\s*=\s*(.*)$")
    value = None
    for line in read_lines(path):
        match = pattern.match(line)
        if match:
            value = match.group(1).strip().strip("\"'")
    return value


def set_kv(path, key, value, quote=True):
    """Set KEY=value in a shell-style file, replacing a commented default if present."""
    lines = read_lines(path)
    newline = f'{key}="{value}"' if quote else f"{key}={value}"
    active = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
    commented = re.compile(r"^\s*#\s*" + re.escape(key) + r"\s*=")
    for index, line in enumerate(lines):
        if active.match(line):
            lines[index] = newline
            break
    else:
        for index, line in enumerate(lines):
            if commented.match(line):
                lines.insert(index + 1, newline)
                break
        else:
            lines.append(newline)
    write_file(path, "\n".join(lines) + "\n")


def unset_kv(path, key):
    """Comment out KEY= lines."""
    lines = read_lines(path)
    active = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
    changed = False
    for index, line in enumerate(lines):
        if active.match(line):
            lines[index] = "#" + line
            changed = True
    if changed:
        write_file(path, "\n".join(lines) + "\n")


def shell_quote(text):
    """Single-quote text for bash."""
    return "'" + str(text).replace("'", "'\"'\"'") + "'"


# ── System detection ────────────────────────────────────────

def os_release():
    """Parsed /etc/os-release."""
    data = {}
    for line in read_lines("/etc/os-release"):
        if "=" in line:
            key, val = line.split("=", 1)
            data[key] = val.strip().strip('"')
    return data


def is_void():
    """True on Void Linux."""
    return os_release().get("ID", "") == "void"


def xbps_arch():
    """XBPS architecture, e.g. x86_64 or x86_64-musl."""
    arch = os.environ.get("XBPS_ARCH") or output(["xbps-uhelper", "arch"])
    if arch:
        return arch
    machine = os.uname().machine
    return machine + ("-musl" if is_musl() else "")


def is_musl():
    """True on a musl-libc install."""
    if os.environ.get("VTT_LIBC"):
        return os.environ["VTT_LIBC"] == "musl"
    arch = os.environ.get("XBPS_ARCH", "")
    if arch:
        return arch.endswith("-musl")
    return bool(glob.glob(p("/lib/ld-musl-*.so.1")) or glob.glob(p("/usr/lib/ld-musl-*.so.1")))


def libc_name():
    """'musl' or 'glibc'."""
    return "musl" if is_musl() else "glibc"


def is_x86_64_glibc():
    """multilib and the nvidia packages exist only on x86_64 glibc."""
    return os.uname().machine == "x86_64" and not is_musl()


def running_kernel():
    """uname -r."""
    return os.uname().release


def is_wayland():
    """True when the user session is Wayland."""
    return bool(os.environ.get("WAYLAND_DISPLAY"))


# ── XBPS ────────────────────────────────────────────────────

_pkg_cache = None
_pkg_stamp = None


def _pkgdb_stamp():
    """Modification time of xbps's package database (changes on every install/remove)."""
    stamps = []
    for path in glob.glob(p("/var/db/xbps/pkgdb-*.plist")):
        try:
            stamps.append(os.stat(path).st_mtime_ns)
        except OSError:
            pass
    return tuple(stamps) or None


def installed_packages(refresh=False):
    """Dict name -> version of installed packages. Re-read only when the package database changed."""
    global _pkg_cache, _pkg_stamp
    stamp = _pkgdb_stamp()
    if _pkg_cache is not None and not refresh and (stamp is None or stamp == _pkg_stamp):
        return _pkg_cache
    _pkg_stamp = stamp
    pkgs = {}
    rc, out = run(["xbps-query", "-l"], timeout=60)
    if rc == 0:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                name, ver = split_pkgver(parts[1])
                pkgs[name] = ver
    _pkg_cache = pkgs
    return pkgs


def invalidate_pkg_cache(force=False):
    """Forget the package cache. Cheap: without force it is only dropped when xbps's database changed."""
    global _pkg_cache
    if force or _pkgdb_stamp() is None or _pkgdb_stamp() != _pkg_stamp:
        _pkg_cache = None


def split_pkgver(pkgver):
    """'foo-bar-1.2_3' -> ('foo-bar', '1.2_3')."""
    match = re.match(r"^(.+)-([^-]+_\d+)$", pkgver)
    if match:
        return match.group(1), match.group(2)
    return pkgver, ""


def is_installed(package):
    """True when package is installed."""
    return package in installed_packages()


def count_installed(packages):
    """Number of packages from the list that are installed."""
    pkgs = installed_packages()
    return sum(1 for name in packages if name in pkgs)


def repo_search(term, regex=False):
    """Search the remote repositories. Returns list of (installed, name, version, desc)."""
    cmd = ["xbps-query", "-Rs", term]
    if regex:
        cmd.insert(1, "--regex")
    rc, out = run(cmd, timeout=60)
    results = []
    if rc != 0:
        return results
    for line in out.splitlines():
        match = re.match(r"^\[(.)\]\s+(\S+)\s+(.*)$", line)
        if match:
            name, ver = split_pkgver(match.group(2))
            results.append((match.group(1) == "*", name, ver, match.group(3).strip()))
    return results


def repo_has(package):
    """True when package exists in a configured repository."""
    rc, _ = run(["xbps-query", "-R", package], timeout=30)
    return rc == 0


def manual_packages():
    """Packages the user installed explicitly (not as dependencies)."""
    out = output(["xbps-query", "-m"], timeout=60)
    return sorted(split_pkgver(line.strip())[0] for line in out.splitlines() if line.strip())


def held_packages():
    """Packages on hold."""
    out = output(["xbps-query", "-H"], timeout=30)
    return sorted(split_pkgver(line.strip())[0] for line in out.splitlines() if line.strip())


def configured_repositories():
    """Repository URLs from the xbps.d files (etc overrides usr/share by file name)."""
    files = {}
    for directory in ("/usr/share/xbps.d", "/etc/xbps.d"):
        for path in sorted(glob.glob(os.path.join(p(directory), "*.conf"))):
            files[os.path.basename(path)] = path
    repos = []
    for name in sorted(files):
        try:
            with open(files[name], encoding="utf-8") as handle:
                for line in handle:
                    line = line.strip()
                    if line.startswith("repository="):
                        repos.append(line.split("=", 1)[1].strip())
        except OSError:
            continue
    return repos


# ── Shell command builders used inside task scripts ─────────

def xi(packages):
    """xbps-install command line for packages."""
    if isinstance(packages, str):
        packages = packages.split()
    return "xbps-install -Sy " + " ".join(shell_quote(x) for x in packages)


def xr(packages, recursive=True):
    """xbps-remove command line for packages (only those installed)."""
    if isinstance(packages, str):
        packages = packages.split()
    installed = [x for x in packages if is_installed(x)] or packages
    flag = "-Ry" if recursive else "-y"
    return f"xbps-remove {flag} " + " ".join(shell_quote(x) for x in installed)


# ── runit ───────────────────────────────────────────────────

SV_DIR = "/etc/sv"
BOOT_RUNSVDIR = "/etc/runit/runsvdir/default"


def runsvdir():
    """Directory of enabled services: /var/service when booted, else the default runlevel."""
    if os.path.isdir(p("/var/service")):
        return "/var/service"
    return BOOT_RUNSVDIR


def available_services():
    """Service names in /etc/sv."""
    try:
        return sorted(
            name for name in os.listdir(p(SV_DIR))
            if os.path.isdir(os.path.join(p(SV_DIR), name)) and not name.startswith(".")
        )
    except OSError:
        return []


def service_exists(name):
    """True when /etc/sv/name exists."""
    return os.path.isdir(p(f"{SV_DIR}/{name}"))


def service_enabled(name):
    """True when the service is linked into the runsvdir."""
    return os.path.lexists(p(f"{runsvdir()}/{name}"))


def enabled_services():
    """Names linked into the runsvdir."""
    try:
        return sorted(os.listdir(p(runsvdir())))
    except OSError:
        return []


def service_status(name):
    """'run', 'down', 'finish', 'fail' or 'off' (not supervised) plus the raw sv line."""
    if not service_enabled(name):
        return "off", ""
    rc, out = run(["sv", "status", name], timeout=10)
    line = out.strip().splitlines()[0] if out.strip() else ""
    word = line.split(":", 1)[0] if line else ""
    if word in ("run", "down", "finish"):
        return word, line
    return "fail", line


def all_service_states():
    """{name: (state, raw line)} for every enabled service, from a single sv call."""
    names = enabled_services()
    if not names:
        return {}
    directory = runsvdir()
    rc, out = run(["sv", "status"] + [f"{directory}/{n}" for n in names], timeout=15)
    states = {}
    for line in out.splitlines():
        match = re.match(r"^(\w+): ([^:]+):", line)
        if match:
            name = os.path.basename(match.group(2).rstrip("/"))
            word = match.group(1)
            states[name] = (word if word in ("run", "down", "finish") else "fail", line)
    for name in names:
        states.setdefault(name, ("fail", ""))
    return states


def sv_enable_cmd(name, start=True):
    """Shell lines that enable a runit service (optionally without starting it now)."""
    target = runsvdir()
    if start:
        return [f"[ -e {target}/{name} ] || ln -s {SV_DIR}/{name} {target}/"]
    # runsv reads the down file only when it starts: link with it present, then drop it,
    # so the service stays down now and comes up normally on the next boot.
    return [
        f"touch {SV_DIR}/{name}/down",
        f"[ -e {target}/{name} ] || ln -s {SV_DIR}/{name} {target}/",
        f"for i in $(seq 1 15); do sv status {name} 2>/dev/null | grep -q '^down' && break; sleep 1; done",
        f"rm -f {SV_DIR}/{name}/down",
    ]


def sv_disable_cmd(name):
    """Shell line that disables (and stops) a runit service."""
    return [f"rm -f {runsvdir()}/{name}"]


def enable_service_now(name):
    """Link a service into the runsvdir from Python. Returns (ok, message)."""
    src = p(f"{SV_DIR}/{name}")
    dst = p(f"{runsvdir()}/{name}")
    if not os.path.isdir(src):
        return False, f"{name}: no such service in {SV_DIR}"
    if os.path.lexists(dst):
        return True, f"{name} already enabled"
    try:
        os.symlink(f"{SV_DIR}/{name}", dst)
        log_success(f"enabled service {name} ({dst} → {SV_DIR}/{name})")
        return True, f"Enabled {name}"
    except OSError as err:
        log_error(f"enable {name}: {err}")
        return False, str(err)


def disable_service_now(name):
    """Remove a service link. Returns (ok, message)."""
    dst = p(f"{runsvdir()}/{name}")
    if not os.path.lexists(dst):
        return True, f"{name} already disabled"
    try:
        os.remove(dst)
        log_success(f"disabled service {name}")
        return True, f"Disabled {name}"
    except OSError as err:
        log_error(f"disable {name}: {err}")
        return False, str(err)


def sv_control(action, name):
    """sv up/down/restart/... Returns (ok, output)."""
    rc, out = run(["sv", action, name], timeout=20)
    (log_success if rc == 0 else log_error)(f"sv {action} {name}: {out.strip()}")
    return rc == 0, out.strip()


# ── Boot-time actions (for changes that must not happen live) ──

BOOT_DIR = "/etc/void-tweak-tool/boot.d"
RC_BEGIN = "# >>> void-tweak-tool boot actions >>>"
RC_END = "# <<< void-tweak-tool boot actions <<<"


def schedule_boot_action(tag, lines):
    """Queue shell lines to run once from /etc/rc.local on the next boot (before runsvdir)."""
    script = "#!/bin/sh\n# queued by Void Linux Tweak Tool; runs once then deletes itself\n" + "\n".join(lines) + "\n"
    write_file(f"{BOOT_DIR}/{tag}.sh", script, backup=False, mode=0o755)
    rc_local = read_file("/etc/rc.local", "#!/bin/sh\n")
    if RC_BEGIN not in rc_local:
        block = (
            f"\n{RC_BEGIN}\n"
            f"for f in {BOOT_DIR}/*.sh; do [ -f \"$f\" ] && sh \"$f\"; rm -f \"$f\"; done\n"
            f"{RC_END}\n"
        )
        write_file("/etc/rc.local", rc_local.rstrip("\n") + "\n" + block, mode=0o755)


def pending_boot_actions():
    """Tags of queued boot actions."""
    return sorted(os.path.basename(x)[:-3] for x in glob.glob(os.path.join(p(BOOT_DIR), "*.sh")))


def cancel_boot_action(tag):
    """Remove a queued boot action."""
    try:
        os.remove(p(f"{BOOT_DIR}/{tag}.sh"))
        log_info(f"cancelled boot action {tag}")
    except OSError:
        pass


# ── Groups ──────────────────────────────────────────────────

def group_exists(group):
    """True when the group exists."""
    return any(line.split(":", 1)[0] == group for line in read_lines("/etc/group"))


def user_groups(user):
    """Supplementary groups of user (read from /etc/group)."""
    groups = []
    for line in read_lines("/etc/group"):
        parts = line.split(":")
        if len(parts) >= 4 and user in parts[3].split(","):
            groups.append(parts[0])
    try:
        primary = grp.getgrgid(pwd.getpwnam(user).pw_gid).gr_name
        if primary not in groups:
            groups.append(primary)
    except KeyError:
        pass
    return sorted(groups)


def in_group(user, group):
    """True when user is in group."""
    return group in user_groups(user)


# ── Misc ────────────────────────────────────────────────────

def human_size(num):
    """Bytes to a readable size."""
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if num < 1024:
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} PiB"


def dir_size(path):
    """Total size of files in path."""
    total = 0
    for dirpath, _dirs, files in os.walk(p(path)):
        for name in files:
            try:
                total += os.lstat(os.path.join(dirpath, name)).st_size
            except OSError:
                pass
    return total


def uptime_text():
    """Uptime as 'Xd Yh Zm'."""
    try:
        secs = int(float(read_file("/proc/uptime", "0").split()[0]))
    except (ValueError, IndexError):
        return "?"
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    return (f"{days}d " if days else "") + f"{hours}h {rem // 60}m"


def boot_action_shell(tag, lines):
    """Shell lines (for a task script) that queue `lines` to run once at the next boot."""
    body = "\n".join(lines)
    return [
        f"mkdir -p {BOOT_DIR}",
        f"cat > {BOOT_DIR}/{tag}.sh <<'VTT_EOF'\n#!/bin/sh\n"
        f"# queued by Void Linux Tweak Tool; runs once\n{body}\nVTT_EOF",
        f"chmod 755 {BOOT_DIR}/{tag}.sh",
        "[ -e /etc/rc.local ] || printf '#!/bin/sh\\n' > /etc/rc.local",
        f"grep -qF {shell_quote(RC_BEGIN)} /etc/rc.local || cat >> /etc/rc.local <<'VTT_EOF'\n\n{RC_BEGIN}\n"
        f"for f in {BOOT_DIR}/*.sh; do [ -f \"$f\" ] && sh \"$f\"; rm -f \"$f\"; done\n{RC_END}\nVTT_EOF",
        "chmod 755 /etc/rc.local",
        f"echo 'Queued for next boot: {tag}'",
    ]


# ── INI files that keep their comments (lightdm.conf, gdm custom.conf, sddm.conf.d) ──

def ini_get(path, section, key):
    """Value of key in [section], ignoring commented lines."""
    current = None
    value = None
    for line in read_lines(path):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            current = stripped[1:-1]
        elif current == section and "=" in stripped and not stripped.startswith(("#", ";")):
            k, v = stripped.split("=", 1)
            if k.strip() == key:
                value = v.strip()
    return value


def ini_set_text(text, section, key, value):
    """Return text with key=value set in [section]; value None comments the key out."""
    lines = text.splitlines()
    sec_start = sec_end = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if sec_start is not None and sec_end is None:
                sec_end = index
            if stripped[1:-1] == section:
                sec_start, sec_end = index, None
    if sec_start is None:
        if value is None:
            return text
        if lines and lines[-1].strip():
            lines.append("")
        lines += [f"[{section}]", f"{key}={value}"]
        return "\n".join(lines) + "\n"
    if sec_end is None:
        sec_end = len(lines)
    active = re.compile(r"^\s*" + re.escape(key) + r"\s*=")
    commented = re.compile(r"^\s*[#;]\s*" + re.escape(key) + r"\s*=")
    for index in range(sec_start + 1, sec_end):
        if active.match(lines[index]):
            if value is None:
                lines[index] = "#" + lines[index]
            else:
                lines[index] = f"{key}={value}"
            return "\n".join(lines) + "\n"
    if value is None:
        return "\n".join(lines) + "\n"
    for index in range(sec_start + 1, sec_end):
        if commented.match(lines[index]):
            lines.insert(index + 1, f"{key}={value}")
            return "\n".join(lines) + "\n"
    lines.insert(sec_start + 1, f"{key}={value}")
    return "\n".join(lines) + "\n"


def ini_set(path, section, key, value):
    """Set (or with value None, comment out) a key in an INI file, keeping comments."""
    write_file(path, ini_set_text(read_file(path), section, key, value))


def sys_glob(pattern):
    """glob() on ROOT, returning system paths (so they can be passed to read_file)."""
    found = glob.glob(p(pattern))
    if ROOT in ("", "/"):
        return found
    return ["/" + os.path.relpath(x, ROOT) for x in found]


# ── Running things as the real user (wallpapers, presets, user config) ──

def user_session_env(user=None):
    """Environment for a command that runs inside the user's graphical session."""
    user = user or sudo_username
    try:
        uid = pwd.getpwnam(user).pw_uid
    except KeyError:
        uid = os.getuid()
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{uid}"
    env = {
        "HOME": user_home(user),
        "USER": user,
        "LOGNAME": user,
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "XDG_RUNTIME_DIR": runtime,
        "LANG": os.environ.get("LANG", "C.UTF-8"),
    }
    for key in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "SWAYSOCK"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    bus = os.environ.get("VTT_USER_DBUS")
    if not bus and not is_root():
        bus = os.environ.get("DBUS_SESSION_BUS_ADDRESS")
    if not bus and os.path.exists(f"{runtime}/bus"):
        bus = f"unix:path={runtime}/bus"
    if bus:
        env["DBUS_SESSION_BUS_ADDRESS"] = bus
    if "SWAYSOCK" not in env:
        socks = glob.glob(f"{runtime}/sway-ipc.{uid}.*.sock")
        if socks:
            env["SWAYSOCK"] = socks[0]
    return env


def as_user_cmd(cmd, user=None):
    """Prefix a command list so it runs as the real user when we are root."""
    user = user or sudo_username
    if is_root() and user != "root":
        # absolute path: the user environment's PATH may not contain /usr/sbin
        runuser = shutil.which("runuser", path="/usr/sbin:/usr/bin:/sbin:/bin") or "runuser"
        return [runuser, "-u", user, "--", *cmd]
    return list(cmd)


def run_as_user(cmd, user=None, timeout=60, detach=False):
    """Run cmd as the real user in their session. Returns (returncode, output)."""
    full = as_user_cmd(cmd, user)
    env = user_session_env(user)
    log_info("as user: " + " ".join(cmd))
    try:
        if detach:
            subprocess.Popen(full, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, start_new_session=True)
            return 0, ""
        res = subprocess.run(full, env=env, capture_output=True, text=True, timeout=timeout)
        return res.returncode, (res.stdout + res.stderr).strip()
    except (OSError, subprocess.SubprocessError) as err:
        return 127, str(err)


def write_user_file(path, content, user=None, backup=True, mode=None):
    """Write a file in the user's home (creating parents), back it up first, and chown it all."""
    user = user or sudo_username
    home_dir = user_home(user)
    if backup and os.path.isfile(path):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(path, f"{path}.vtt-{stamp}.bak")
        chown_to_user(f"{path}.vtt-{stamp}.bak", user)
        log_info(f"backup: {path}.vtt-{stamp}.bak")
    parent = os.path.dirname(path)
    missing = []
    probe = parent
    while probe.startswith(home_dir) and probe != home_dir and not os.path.isdir(probe):
        missing.append(probe)
        probe = os.path.dirname(probe)
    os.makedirs(parent, exist_ok=True)
    for directory in missing:
        chown_to_user(directory, user)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)
    if mode is not None:
        os.chmod(path, mode)
    chown_to_user(path, user)
    log_success(f"wrote {path}")


BROWSERS = ["firefox", "librewolf", "chromium", "brave-browser", "brave", "vivaldi-stable", "google-chrome-stable",
            "qutebrowser", "falkon", "epiphany", "midori", "netsurf-gtk"]


def open_url(url, user=None):
    """Open a web page in the user's browser, as the user. Returns (ok, how). Blocks up to ~2.5 s per try.

    Void does not install xdg-utils by default, so xdg-open is often missing: fall back to `gio open`
    (part of GLib, always present with GTK) and then to any installed browser.
    """
    if not re.match(r"^https?://[^\s'\"]+$", url):
        return False, "not a web address"
    # 1) the opener the launcher started inside the user's session (reliable: real environment, no PAM)
    fifo = os.environ.get("VTT_OPEN_FIFO")
    if fifo and os.path.exists(fifo):
        import time
        for attempt in range(5):  # the opener re-opens the pipe after each link: retry briefly
            try:
                handle = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)  # fails at once if nobody is listening
                try:
                    os.write(handle, (url + "\n").encode())
                finally:
                    os.close(handle)
                log_info(f"asked the session opener to open {url} (its log: ~/.cache/void-tweak-tool/open.log)")
                return True, "session"
            except OSError as err:
                if attempt == 4:
                    log_warn(f"session opener not available ({err}); starting a browser directly")
                time.sleep(0.1)
    # 2) start a handler as the user ourselves
    tries = [["xdg-open", url], ["gio", "open", url]] + [[b, url] for b in BROWSERS]
    env = user_session_env(user)
    for cmd in tries:
        path = which(cmd[0])
        if not path:
            continue
        errors = tempfile.TemporaryFile()
        try:
            proc = subprocess.Popen(as_user_cmd([path] + cmd[1:], user), env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=errors, start_new_session=True)
        except OSError as err:
            log_warn(f"{cmd[0]}: {err}")
            continue
        try:
            code = proc.wait(timeout=2.5)
        except subprocess.TimeoutExpired:
            code = 0  # still running: a browser that stays in the foreground
        if code == 0:
            log_info(f"opened {url} with {cmd[0]}")
            return True, cmd[0]
        errors.seek(0)
        log_warn(f"{cmd[0]} could not open {url} (exit {code}): {errors.read(400).decode('utf-8', 'replace').strip()}")
    log_warn(f"no way to open {url}: install xdg-utils or a web browser")
    return False, "no browser or URL handler found"
