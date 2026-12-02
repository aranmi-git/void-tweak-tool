# ============================================================
# Void Linux Tweak Tool - repositories and mirrors (logic)
# ============================================================
"""Optional repositories, mirror selection and ignorepkg handling."""

import os
import re
import time
import urllib.request

import functions as fn

DEFAULT_MIRROR = "https://repo-default.voidlinux.org"
IGNORE_CONF = "/etc/xbps.d/90-void-tweak-tool-ignore.conf"

# package, title, description, glibc-x86_64 only
OPTIONAL_REPOS = [
    ("void-repo-nonfree", "nonfree",
     "Software with non-free licenses: NVIDIA drivers, intel-ucode, Steam on multilib, Discord…", False),
    ("void-repo-multilib", "multilib",
     "32-bit libraries for x86_64 (Steam, Wine, 32-bit games).", True),
    ("void-repo-multilib-nonfree", "multilib-nonfree",
     "32-bit non-free libraries (nvidia-libs-32bit, steam).", True),
    ("void-repo-debug", "debug",
     "Debug symbols (-dbg packages) for troubleshooting crashes.", False),
]


def load_mirrors():
    """List of dicts (url, region, location, tier). Prefers the xmirror package's list."""
    for path in ("/usr/share/xmirror/mirrors.lst", os.path.join(fn.DATA_DIR, "mirrors.lst")):
        mirrors = parse_mirror_list(fn.read_file(path) if path.startswith("/usr/share/xmirror")
                                    else _read_local(path))
        if mirrors:
            return mirrors
    return [{"url": DEFAULT_MIRROR, "region": "World", "location": "Default", "tier": "1"}]


def _read_local(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def parse_mirror_list(text):
    """Parse a tab separated mirror list; the column holding '://' is the URL."""
    mirrors = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        urls = [c for c in cols if "://" in c]
        if not urls:
            continue
        url_index = cols.index(urls[0])
        url = urls[0].strip().rstrip("/")
        if not valid_mirror(url):
            continue
        rest = [c.strip() for i, c in enumerate(cols) if i != url_index]
        region = rest[0] if rest else ""
        location = rest[1] if len(rest) > 1 else ""
        tier = rest[2] if len(rest) > 2 else ""
        mirrors.append({"url": url, "region": region, "location": location, "tier": tier})
    seen, unique = set(), []
    for mirror in mirrors:
        if mirror["url"] not in seen:
            seen.add(mirror["url"])
            unique.append(mirror)
    return unique


def valid_mirror(url):
    """Only plain http(s) URLs: the value ends up in a sed expression."""
    return bool(re.match(r"^https?://[A-Za-z0-9._~:/%-]+$", url))


def current_mirror():
    """Base URL of the main repository."""
    for repo in fn.configured_repositories():
        if "/current" in repo:
            return repo.split("/current", 1)[0].rstrip("/")
    return DEFAULT_MIRROR


def mirror_label(mirror):
    """Text for the dropdown."""
    extra = ", ".join(x for x in (mirror["location"], f"tier {mirror['tier']}" if mirror["tier"] else "") if x)
    return f"{mirror['url']}  ({extra})" if extra else mirror["url"]


def repodata_url(base):
    """URL of the repodata file for this machine, used for the speed test."""
    arch = fn.xbps_arch()
    if arch.endswith("-musl"):
        return f"{base}/current/musl/{arch}-repodata"
    if arch.startswith("aarch64"):
        return f"{base}/current/aarch64/{arch}-repodata"
    return f"{base}/current/{arch}-repodata"


def measure(base, timeout=6):
    """Seconds for a HEAD request to the mirror's repodata, or None."""
    start = time.time()
    try:
        req = urllib.request.Request(repodata_url(base), method="HEAD",
                                     headers={"User-Agent": "void-tweak-tool"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status >= 400:
                return None
        return time.time() - start
    except Exception:
        return None


def set_mirror_steps(base):
    """Shell steps that point every official repository file at base (the documented manual method)."""
    base = base.rstrip("/")
    if not valid_mirror(base):
        raise ValueError(f"not a valid mirror URL: {base}")
    expr = fn.shell_quote(f"s|^repository=https?://.*/current|repository={base}/current|")
    return [
        ("Copy the repository files to /etc/xbps.d and point them at the new mirror", [
            "mkdir -p /etc/xbps.d",
            "for f in /usr/share/xbps.d/*-repository-*.conf; do",
            "  [ -e \"$f\" ] || continue",
            "  b=$(basename \"$f\")",
            "  [ -e /etc/xbps.d/$b ] && cp /etc/xbps.d/$b /etc/xbps.d/$b.vtt-$(date +%Y%m%d-%H%M%S).bak",
            f"  sed -E {expr} \"$f\" > /etc/xbps.d/$b",
            "  echo \"$b: $(grep ^repository= /etc/xbps.d/$b)\"",
            "done",
        ]),
        ("Synchronize with the new mirror", ["xbps-install -Sy"]),
        ("Verify", ["xbps-query -L"]),
    ]


def reset_mirror_steps():
    """Remove our /etc/xbps.d copies so the defaults in /usr/share/xbps.d apply again."""
    return [
        ("Remove mirror overrides from /etc/xbps.d", [
            "for f in /usr/share/xbps.d/*-repository-*.conf; do",
            "  b=$(basename \"$f\")",
            "  [ -e /etc/xbps.d/$b ] || continue",
            "  mv /etc/xbps.d/$b /etc/xbps.d/$b.vtt-$(date +%Y%m%d-%H%M%S).bak && echo \"reset $b\"",
            "done; true",
        ]),
        ("Synchronize", ["xbps-install -Sy"]),
        ("Verify", ["xbps-query -L"]),
    ]


def repo_toggle_steps(package, enable):
    """Install/remove a void-repo-* package and resync."""
    mirror = current_mirror()
    if enable:
        steps = [(f"Install {package}", [fn.xi(package)])]
        if mirror != DEFAULT_MIRROR:
            # new repo files default to repo-default; keep them on the chosen mirror
            steps += set_mirror_steps(mirror)[:1]
        steps.append(("Synchronize (imports the repository key)", ["xbps-install -Sy"]))
        return steps
    name = package.replace("void-repo-", "")
    return [
        (f"Remove {package}", [f"xbps-remove -y {package}"]),
        ("Remove its mirror override", [f"rm -f /etc/xbps.d/*-repository-{name}.conf"]),
        ("Synchronize", ["xbps-install -Sy"]),
    ]


def ignored_packages():
    """Packages in our ignorepkg file."""
    return [line.split("=", 1)[1].strip() for line in fn.read_lines(IGNORE_CONF)
            if line.strip().startswith("ignorepkg=")]


def save_ignored(packages):
    """Rewrite the ignorepkg file."""
    if not packages:
        try:
            os.remove(fn.p(IGNORE_CONF))
            fn.log_info(f"removed {IGNORE_CONF}")
        except OSError:
            pass
        return
    body = "# Managed by Void Linux Tweak Tool. See xbps.d(5): ignorepkg\n"
    body += "".join(f"ignorepkg={name}\n" for name in sorted(set(packages)))
    fn.write_file(IGNORE_CONF, body)


def ensure_repo_steps(*packages):
    """Steps that enable the given void-repo-* packages when missing (empty list if all present)."""
    missing = [x for x in packages if not fn.is_installed(x)]
    if not missing:
        return []
    steps = [(f"Enable repository {' '.join(missing)}", [fn.xi(missing)])]
    mirror = current_mirror()
    if mirror != DEFAULT_MIRROR:
        steps += set_mirror_steps(mirror)[:1]
    steps.append(("Synchronize (imports the repository key)", ["xbps-install -Sy"]))
    return steps
