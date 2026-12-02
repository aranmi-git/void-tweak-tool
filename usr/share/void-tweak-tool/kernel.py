# ============================================================
# Void Linux Tweak Tool - kernels (logic)
# ============================================================
"""Kernel series, meta packages, vkpurge and initramfs."""

import re

import functions as fn
import repos

SERIES_RE = re.compile(r"^linux(\d+)\.(\d+)$")
META = ["linux", "linux-lts", "linux-mainline"]


def series_key(name):
    """Sort key for linuxX.Y."""
    match = SERIES_RE.match(name)
    return (int(match.group(1)), int(match.group(2))) if match else (0, 0)


def installed_series():
    """Installed linuxX.Y packages with versions, newest first."""
    pkgs = fn.installed_packages()
    names = [n for n in pkgs if SERIES_RE.match(n)]
    return sorted(((n, pkgs[n]) for n in names), key=lambda x: series_key(x[0]), reverse=True)


def running_series():
    """'linux6.12' for kernel 6.12.10_1."""
    match = re.match(r"^(\d+)\.(\d+)", fn.running_kernel())
    return f"linux{match.group(1)}.{match.group(2)}" if match else ""


def available_series():
    """linuxX.Y series in the repositories, newest first."""
    found = fn.repo_search(r"^linux[0-9]+\.[0-9]+-[0-9]", regex=True)
    names = {name: (ver, desc) for _inst, name, ver, desc in found if SERIES_RE.match(name)}
    return sorted(((n, *names[n]) for n in names), key=lambda x: series_key(x[0]), reverse=True)


def meta_target(meta):
    """Which series a meta package currently pulls in (e.g. linux -> linux6.12)."""
    out = fn.output(["xbps-query", "-x", meta]) or fn.output(["xbps-query", "-Rx", meta])
    for line in out.splitlines():
        name = re.split(r"[<>=]", line.strip())[0]
        if SERIES_RE.match(name):
            return name
    return ""


def installed_meta():
    """Installed kernel meta packages."""
    return [m for m in META if fn.is_installed(m)]


def headers_wanted():
    """True when DKMS or any headers package is installed (so new kernels need headers too)."""
    pkgs = fn.installed_packages()
    return "dkms" in pkgs or any(n.endswith("-headers") and n.startswith("linux") for n in pkgs)


def install_steps(series):
    """Install a kernel series (and headers when DKMS is in use)."""
    pkgs = [series] + ([f"{series}-headers"] if headers_wanted() else [])
    return [(f"Install {' '.join(pkgs)}", [fn.xi(pkgs)])]


def remove_steps(series):
    """Remove a kernel series and its headers."""
    pkgs = [series] + ([f"{series}-headers"] if fn.is_installed(f"{series}-headers") else [])
    return [(f"Remove {' '.join(pkgs)}", [f"xbps-remove -y {' '.join(pkgs)}"]),
            ("Clean leftover kernel files", ["vkpurge rm all || true"])]


def switch_meta_steps(target):
    """Make target ('linux-lts', 'linux-mainline' or 'linux') the default kernel meta package.

    base-system depends on 'linux', so moving away from it needs ignorepkg=linux.
    """
    steps = []
    others = [m for m in META if m != target and fn.is_installed(m)]
    headers = [f"{target}-headers"] if headers_wanted() and fn.repo_has(f"{target}-headers") else []
    if target == "linux":
        steps.append(("Stop ignoring the linux meta package",
                      [f"sed -i '/^ignorepkg=linux$/d' {repos.IGNORE_CONF} 2>/dev/null || true"]))
    else:
        steps.append(("Ignore the linux meta package (base-system depends on it)", [
            "mkdir -p /etc/xbps.d",
            f"grep -qx 'ignorepkg=linux' {repos.IGNORE_CONF} 2>/dev/null || "
            f"echo 'ignorepkg=linux' >> {repos.IGNORE_CONF}",
        ]))
    steps.append((f"Install {target}", [fn.xi([target] + headers)]))
    if others:
        others_headers = [f"{m}-headers" for m in others if fn.is_installed(f"{m}-headers")]
        steps.append((f"Remove meta package(s) {' '.join(others)} (installed kernels stay until you remove them)",
                      [f"xbps-remove -y {' '.join(others + others_headers)}"]))
    return steps


def vkpurge_list():
    """Old kernel versions vkpurge can remove."""
    return [x for x in fn.output(["vkpurge", "list"]).splitlines() if x.strip()]


def initramfs_steps():
    """Regenerate initramfs (dracut) for every installed series."""
    series = [n for n, _v in installed_series()]
    return [(f"Reconfigure {n} (rebuilds initramfs, updates the boot loader)",
             [f"xbps-reconfigure -f {n}"]) for n in series]


# ── GRUB kernel command line ──

GRUB_DEFAULT = "/etc/default/grub"


def grub_installed():
    """True when GRUB is present."""
    return fn.is_installed("grub") or bool(fn.read_file(GRUB_DEFAULT))


def grub_cmdline():
    """GRUB_CMDLINE_LINUX_DEFAULT value."""
    return fn.get_kv(GRUB_DEFAULT, "GRUB_CMDLINE_LINUX_DEFAULT") or ""


def grub_cmdline_steps(value):
    """Write the command line and run update-grub."""
    value = re.sub(r"[\"'\\|&]", "", value)  # these would break the sed expression or the quoting
    assignment = f'GRUB_CMDLINE_LINUX_DEFAULT="{value}"'
    expr = fn.shell_quote(f"s|^#\\?GRUB_CMDLINE_LINUX_DEFAULT=.*|{assignment}|")
    return [
        ("Back up /etc/default/grub", [f"cp {GRUB_DEFAULT} {GRUB_DEFAULT}.vtt-$(date +%Y%m%d-%H%M%S).bak"]),
        ("Set GRUB_CMDLINE_LINUX_DEFAULT", [
            f"grep -q '^#\\?GRUB_CMDLINE_LINUX_DEFAULT=' {GRUB_DEFAULT} && sed -i {expr} {GRUB_DEFAULT} || "
            f"echo {fn.shell_quote(assignment)} >> {GRUB_DEFAULT}",
            f"grep '^GRUB_CMDLINE_LINUX_DEFAULT=' {GRUB_DEFAULT}",
        ]),
        ("Update GRUB", ["update-grub"]),
    ]
