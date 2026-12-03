# ============================================================
# Void Linux Tweak Tool - rices (logic)
# ============================================================
"""Install other people's desktop setups ("rices") the Void way.

A rice is downloaded with git into ~/.local/share/void-tweak-tool/rices/<owner>__<repo>.
The tool then reads the repository's layout, works out which programs the configs are
for, installs those programs with xbps, and copies the configs into your home. Every
file or folder it replaces is moved aside first (…vtt-<date>.bak) and listed in a
manifest, so "Restore" can put everything back. A rice's own install script is never
run: those are written for Arch (pacman, yay, systemd). The two exceptions are shells
whose authors ship an installer that supports Void (see VOID_INSTALLERS).
"""

import os
import re

import functions as fn
from rices_data import DEPMAP, RICES, TARGETS, VOID_INSTALLERS

STORE = ".local/share/void-tweak-tool/rices"   # relative to $HOME
SKIP_DIRS = {".git", ".github", ".gitlab", "screenshots", "screenshot", "preview", "previews", "assets",
                 "images", "img",
             "docs", "doc", ".assets", "media", "demo", "showcase", "readme", ".readme", "misc"}
SKIP_DOTFILES = {".git", ".github", ".gitignore", ".gitmodules", ".gitattributes", ".DS_Store", ".editorconfig",
                 ".stow-local-ignore", ".pre-commit-config.yaml", ".chezmoiignore", ".chezmoiroot", ".gitlab-ci.yml",
                 ".prettierrc", ".luarc.json", ".stylua.toml", ".markdownlint.json", ".mailmap", ".envrc",
                 ".ssh", ".gnupg", ".password-store", ".netrc", ".git-credentials"}
WALLPAPER_DIRS = re.compile(r"^(wallpapers?|walls?|backgrounds?)$", re.I)
INSTALL_SCRIPTS = re.compile(r"^(install|setup|bootstrap|deploy)(\.sh|\.py)?$|^Makefile$", re.I)


def slug(repo):
    """owner/repo -> owner__repo."""
    return repo.replace("/", "__")


def store_dir(user=None):
    """Where rices are downloaded."""
    return os.path.join(fn.user_home(user or fn.sudo_username), STORE)


def repo_dir(repo, user=None):
    """Local clone of a rice."""
    return os.path.join(store_dir(user), slug(repo))


def manifest_path(repo, user=None):
    """List of everything a rice install replaced."""
    return os.path.join(store_dir(user), slug(repo) + ".manifest")


def is_downloaded(repo, user=None):
    """True when the clone exists."""
    return os.path.isdir(os.path.join(repo_dir(repo, user), ".git"))


def is_installed(repo, user=None):
    """True when a manifest exists (configs were copied)."""
    return os.path.isfile(manifest_path(repo, user))


# ── Step 1: download ──

def download_steps(repo, user=None):
    """Clone (or update) the rice as the user."""
    user = user or fn.sudo_username
    target = repo_dir(repo, user)
    as_user = f"runuser -u {fn.shell_quote(user)} --"
    steps = []
    if not fn.which("git") and not fn.is_installed("git"):
        steps.append(("Install git", [fn.xi("git")]))
    steps.append((f"Download {repo}", [
        f"{as_user} mkdir -p {fn.shell_quote(store_dir(user))}",
        f"if [ -d {fn.shell_quote(target)}/.git ]; then "
        f"{as_user} git -C {fn.shell_quote(target)} pull --ff-only --recurse-submodules || true; else "
        f"{as_user} git clone --depth 1 --recurse-submodules --shallow-submodules "
        f"https://github.com/{repo}.git {fn.shell_quote(target)}; fi",
        f"echo \"$(find {fn.shell_quote(target)} -type f -not -path '*/.git/*' | wc -l) files downloaded\"",
    ]))
    return steps


# ── Step 2: read the layout ──

THEME_TARGETS = [
    # (regex on a folder's files, where its parent-level folder is installed)
    ("gtk", ".local/share/themes"), ("icons", ".local/share/icons"), ("laf", ".local/share/plasma/look-and-feel"),
    ("aurorae", ".local/share/aurorae/themes"),
]
DCONF_ROOT = re.compile(r"^\[(org|com|apps|ca|io|net|desktop)/", re.M)


def list_files(root):
    """Every file in a checkout, relative, without .git."""
    files = []
    for dirpath, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".git")]
        for name in names:
            files.append(os.path.relpath(os.path.join(dirpath, name), root))
    return files


def _top_dirs(files, prefix):
    """Direct child folders of prefix ('' = repo root)."""
    found = set()
    plen = len(prefix) + 1 if prefix else 0
    for f in files:
        if prefix and not f.startswith(prefix + "/"):
            continue
        rest = f[plen:].split("/")
        if len(rest) > 1:
            found.add(rest[0])
    return sorted(found)


def _top_files(files, prefix):
    plen = len(prefix) + 1 if prefix else 0
    return sorted(f[plen:] for f in files if (f.startswith(prefix + "/") if prefix else True) and "/" not in f[plen:])


def _join(*parts):
    return "/".join(p for p in parts if p)


def home_roots(files):
    """Folders that mirror $HOME (contain .config), at most two levels deep."""
    roots = set()
    for f in files:
        parts = f.split("/")
        if ".config" in parts[:3]:
            index = parts.index(".config")
            root = "/".join(parts[:index])
            if not any(p in SKIP_DIRS for p in parts[:index]):
                roots.add(root)
    return sorted(roots, key=lambda r: (r.count("/"), r))


def signature_hits(files, target):
    """Files that prove a repo has a config for target."""
    return [f for f in files if re.search(TARGETS[target]["signature"], f)]


def _other_targets(files_under):
    return {t for t in TARGETS if signature_hits(files_under, t)}


def plan_from_files(files, target, repo, home_dir, checkout):
    """Pure planning: list of copies (src, dest), packages, dconf files and notes, from a file list."""
    copies, warnings, apps, dconf = [], [], set(), []
    hits = signature_hits(files, target)
    roots = home_roots(files)
    # keep the home roots that hold this target (multi-variant repos) plus neutral ones (shared shell configs…)
    chosen = []
    for root in roots:
        under = [f for f in files if f.startswith(root + "/")] if root else files
        if root == "" and len(roots) > 1:
            under = [f for f in files if not any(f.startswith(r + "/") for r in roots if r)]
        if any(h.startswith(root + "/") or not root for h in hits):
            chosen.append(root)
        elif not _other_targets(under) and not (hits and any(
                f"/.config/{TARGETS[target]['app_dir']}/" in "/" + x for x in under)):
            chosen.append(root)  # neutral root (shell configs…), but not a theme variant of this desktop
    targeted = [r for r in chosen if any(h.startswith(r + "/") if r else True for h in hits)]
    if len(targeted) > 1:
        # several variants for the same desktop: use the first, keep neutral roots
        keep = targeted[0]
        chosen = [r for r in chosen if r == keep or r not in targeted]
        warnings.append(f"This repository has several setups for {TARGETS[target]['title']}; using '{keep or '/'}'.")
    for root in chosen:
        cfg = _join(root, ".config")
        for child in _top_dirs(files, cfg):
            copies.append((_join(cfg, child), f"{home_dir}/.config/{child}"))
            apps.add(child)
        for name in _top_files(files, cfg):
            copies.append((_join(cfg, name), f"{home_dir}/.config/{name}"))
            apps.add(name)
        for sub in (".local/share/themes", ".local/share/icons", ".local/share/fonts", ".local/share/applications",
                    ".local/share/plasma", ".local/share/color-schemes", ".local/share/aurorae", ".local/share/konsole",
                    ".local/share/gnome-shell/extensions", ".local/bin", ".themes", ".icons", ".fonts"):
            base = _join(root, sub)
            for child in _top_dirs(files, base) + _top_files(files, base):
                copies.append((_join(base, child), f"{home_dir}/{sub}/{child}"))
        for name in _top_files(files, root):
            if name.startswith(".") and name not in SKIP_DOTFILES:
                copies.append((_join(root, name), f"{home_dir}/{name}"))
    app_dir = TARGETS[target]["app_dir"]
    config_hits = [h for h in hits if app_dir in h.split("/")[:-1] or h.split("/")[-1].startswith(app_dir)]
    config_hits = [h for h in config_hits if not re.search(r"(^|/)(themes?|icons?|look-and-feel|aurorae|dconf)/", h)]
    if not chosen and config_hits:
        # no $HOME mirror: the folder above the app folder is a ~/.config equivalent
        parts = config_hits[0].split("/")
        app_index = next((i for i, p in enumerate(parts) if p == app_dir or p in DEPMAP), len(parts) - 1)
        croot = "/".join(parts[:app_index])
        for child in _top_dirs(files, croot):
            if child not in SKIP_DIRS and not child.startswith(".") and not WALLPAPER_DIRS.match(child) \
                    and child not in ("themes", "icons", "fonts", "scripts", "bin"):
                copies.append((_join(croot, child), f"{home_dir}/.config/{child}"))
                apps.add(child)
        for name in _top_files(files, croot):
            path = _join(croot, name)
            plain = not re.search(r"\.(md|txt|png|jpe?g|gif|webp|svg|sh|py|nix|lock|json)$|^(LICENSE|README|COPYING|"
                                  r"Makefile|\.)", name, re.I)
            if re.search(TARGETS[target]["signature"], path) or (croot and plain) or (
                    not croot and re.search(r"(rc|\.(ini|conf|toml|kdl|yml|yaml))$", name)):
                copies.append((path, f"{home_dir}/.config/{name}"))
                apps.add(name)
    # theme packs anywhere (GTK themes, icon/cursor themes, Plasma global themes, colour schemes, window decorations)
    theme_dirs = {}
    for f in files:
        parts = f.split("/")
        if any(p in (".git", "node_modules") for p in parts) or ".local" in parts or ".config" in parts:
            continue
        if len(parts) >= 3 and parts[-2] in ("gtk-3.0", "gtk-4.0") and parts[-1].endswith(".css"):
            theme_dirs["/".join(parts[:-2])] = ".local/share/themes"
        elif len(parts) >= 2 and parts[-1] == "index.theme" and "/".join(parts[:-1]) not in theme_dirs:
            theme_dirs.setdefault("/".join(parts[:-1]), ".local/share/icons")
        elif "look-and-feel" in parts and parts[-1] in ("metadata.json", "metadata.desktop"):
            theme_dirs["/".join(parts[:-1])] = ".local/share/plasma/look-and-feel"
        elif "aurorae" in parts and parts[-1] in ("metadata.desktop", "decoration.svg", "decoration.svgz"):
            theme_dirs["/".join(parts[:-1])] = ".local/share/aurorae/themes"
        elif f.endswith(".colors") and "color-schemes" not in parts[:-1] and len(parts) <= 4:
            copies.append((f, f"{home_dir}/.local/share/color-schemes/{parts[-1]}"))
    for src, dest_base in sorted(theme_dirs.items()):
        if dest_base == ".local/share/icons" and any(src.startswith(t + "/") or src == t
                                                     for t, d in theme_dirs.items() if d == ".local/share/themes"):
            continue
        name = src.split("/")[-1]
        copies.append((src, f"{home_dir}/{dest_base}/{name}"))
    # wallpapers
    for f in files:
        parts = f.split("/")
        for i, p in enumerate(parts[:4]):
            if WALLPAPER_DIRS.match(p):
                src = "/".join(parts[:i + 1])
                dest = f"{home_dir}/Pictures/Wallpapers/{repo.split('/')[-1]}/{p}"
                if (src, dest) not in copies:
                    copies.append((src, dest))
                break
    # dconf dumps for desktops that keep settings there
    keys = TARGETS[target].get("dconf_keys")
    if keys:
        for f in files:
            if f.endswith(".dconf") or "/dconf/" in f:
                name = f.lower()
                if any(k in name for k in keys) or re.search(r"(^|/)(dconf[^/]*|settings[^/]*\.dconf)$", name):
                    dconf.append(f)
    # packages
    packages = list(TARGETS[target]["packages"])
    other_desktops = {t["app_dir"] for key, t in TARGETS.items() if key != target}
    for app in sorted(apps - other_desktops):
        for package in DEPMAP.get(app, []):
            if package not in packages:
                packages.append(package)
    if apps & {"hypr", "ags"}:
        warnings.append("Contains Hyprland/AGS configs: Hyprland is not in Void's repositories, so those parts "
                        "will not be used.")
    if any(INSTALL_SCRIPTS.match(x) for x in _top_files(files, "")) and repo not in VOID_INSTALLERS:
        warnings.append("The rice's own install script is not run (it is written for other distributions). "
                        "Its README may list extra steps, fonts or programs.")
    if any("gnome-shell/extensions" in d for _s, d in copies):
        warnings.append("GNOME extensions are copied; turn them on in the Extensions app after logging in again.")
    unknown = sorted(a for a in apps if a not in DEPMAP and not a.endswith(("rc", ".conf", ".ini", ".toml", ".json")))
    if unknown:
        warnings.append("Configs without a known Void package (copied anyway): " + ", ".join(unknown[:15]))
    # last copy to a destination wins; drop exact duplicates
    final = {}
    for src, dest in copies:
        final[dest] = src
    ordered = []
    for src, dest in copies:
        if final.get(dest) == src and (os.path.join(checkout, src), dest) not in ordered:
            ordered.append((os.path.join(checkout, src), dest))
    return {"copies": ordered, "packages": packages, "warnings": warnings, "apps": sorted(apps),
            "dconf": [os.path.join(checkout, f) for f in dconf[:3]]}


def plan(repo, target, user=None):
    """What installing a rice would do (reads the downloaded checkout)."""
    user = user or fn.sudo_username
    checkout = repo_dir(repo, user)
    result = plan_from_files(list_files(checkout), target, repo, fn.user_home(user), checkout)
    good = []
    for path in result["dconf"]:
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                if DCONF_ROOT.search(handle.read(4096)):
                    good.append(path)
        except OSError:
            pass
    result["dconf"] = good
    if not result["copies"] and not good:
        result["warnings"].insert(0, "Could not find anything to install in this repository.")
    return result


# ── Step 3: install ──

def with_check(the_plan, target, repo, user=None):
    """Plan plus the compatibility check: extra packages, SwayFX swap, extra copies, fixes, problems."""
    import rice_check
    user = user or fn.sudo_username
    checkout = repo_dir(repo, user)
    result = rice_check.check(the_plan, target, list_files(checkout), checkout, fn.user_home(user))
    merged = dict(the_plan)
    packages = list(the_plan["packages"])
    for package in result["packages"]:
        if package not in packages:
            packages.append(package)
    if result["swap"]:
        old, new = result["swap"]
        packages = [new if p == old else p for p in packages]
    merged["packages"] = packages
    merged["swap"] = result["swap"]
    merged["copies"] = list(the_plan["copies"]) + [c for c in result["extra_copies"]
                                                    if c[1] not in {d for _s, d in the_plan["copies"]}]
    merged["check"] = result
    return merged


def install_steps(repo, the_plan, user=None):
    """Install packages, back up what would be overwritten, copy the configs, write the manifest."""
    user = user or fn.sudo_username
    manifest = manifest_path(repo, user)
    missing = [p for p in the_plan["packages"] if not fn.is_installed(p)]
    steps = []
    swap = the_plan.get("swap")
    if swap and fn.is_installed(swap[0]) and not fn.is_installed(swap[1]):
        old, new = swap
        steps.append((f"Replace {old} with {new} (they cannot be installed together)",
                      [f"xbps-remove -y {old}", fn.xi(new)]))
        missing = [p for p in missing if p != new]
    if the_plan.get("dconf") and "dconf" not in missing and not fn.is_installed("dconf"):
        missing.append("dconf")
    if missing:
        steps.append((f"Install {len(missing)} package(s) the configs need", [fn.xi(missing)]))
    lines = ["stamp=$(date +%Y%m%d-%H%M%S)", f": > {fn.shell_quote(manifest)}"]
    for src, dest in the_plan["copies"]:
        s, d = fn.shell_quote(src), fn.shell_quote(dest)
        lines.append(f"if [ -e {d} ] || [ -L {d} ]; then mv {d} {d}.vtt-$stamp.bak; "
                     f"printf '%s\\t%s\\n' {d} {d}.vtt-$stamp.bak >> {fn.shell_quote(manifest)}; "
                     f"else printf '%s\\t-\\n' {d} >> {fn.shell_quote(manifest)}; fi")
        lines.append(f"mkdir -p \"$(dirname {d})\" && cp -a {s} {d} && "
                     f"chown -R {fn.shell_quote(user)}: {d}")
    if the_plan.get("dconf"):
        env = fn.user_session_env(user)
        bus = env.get("DBUS_SESSION_BUS_ADDRESS", "")
        backup = os.path.join(store_dir(user), slug(repo) + ".dconf-backup")
        run = f"runuser -u {fn.shell_quote(user)} -- env DBUS_SESSION_BUS_ADDRESS={fn.shell_quote(bus)}"
        lines.append(f"if {run} dconf dump / > {fn.shell_quote(backup)}; then "
                     f"printf 'DCONF\\t%s\\n' {fn.shell_quote(backup)} >> {fn.shell_quote(manifest)}; fi")
        for path in the_plan["dconf"]:
            lines.append(f"{run} dconf load / < {fn.shell_quote(path)} && echo 'loaded {os.path.basename(path)}' || "
                         "echo 'dconf settings could not be loaded (log in to the desktop and install again)'")
    lines.append(f"chown {fn.shell_quote(user)}: {fn.shell_quote(manifest)}")
    lines.append(f"echo \"$(wc -l < {fn.shell_quote(manifest)}) items copied; replaced items were backed up\"")
    steps.append((f"Back up and copy {len(the_plan['copies'])} item(s)", lines))
    return steps


def void_installer_steps(repo, user=None):
    """Shells whose authors support Void: run their installer as the user (it asks for sudo itself)."""
    user = user or fn.sudo_username
    command = VOID_INSTALLERS[repo]
    return [(f"Run the {repo} installer as {user}", [
        f"cd {fn.shell_quote(repo_dir(repo, user))}",
        f"runuser -u {fn.shell_quote(user)} -- {command}",
    ])]


def restore_steps(repo, user=None):
    """Undo an install using its manifest: remove copied items, move backups back."""
    user = user or fn.sudo_username
    manifest = manifest_path(repo, user)
    return [("Put your previous files back", [
        f"[ -f {fn.shell_quote(manifest)} ] || {{ echo 'Nothing to restore.'; exit 0; }}",
        "while IFS=$(printf '\\t') read -r dest backup; do",
        "  [ -n \"$dest\" ] || continue",
        "  if [ \"$dest\" = DCONF ]; then " + _dconf_restore(user) + "; continue; fi",
        "  rm -rf \"$dest\"",
        "  if [ \"$backup\" != - ] && [ -e \"$backup\" ]; then mv \"$backup\" \"$dest\"; echo \"restored $dest\";"
        " else echo \"removed $dest\"; fi",
        f"done < {fn.shell_quote(manifest)}",
        f"rm -f {fn.shell_quote(manifest)}",
    ])]


def _dconf_restore(user):
    user = user or fn.sudo_username
    bus = fn.user_session_env(user).get("DBUS_SESSION_BUS_ADDRESS", "")
    run = f"runuser -u {fn.shell_quote(user)} -- env DBUS_SESSION_BUS_ADDRESS={fn.shell_quote(bus)}"
    return (f"{run} dconf reset -f / && {run} dconf load / < \"$backup\" && echo 'desktop settings restored' || "
            "echo 'could not restore desktop settings'")


def installed_after(repo, user=None):
    """Other rices whose install is newer than this one (restore those first)."""
    mine = manifest_path(repo, user)
    try:
        stamp = os.path.getmtime(mine)
    except OSError:
        return []
    newer = []
    for name in os.listdir(store_dir(user)):
        path = os.path.join(store_dir(user), name)
        if name.endswith(".manifest") and path != mine and os.path.getmtime(path) > stamp:
            newer.append(name[:-9].replace("__", "/", 1))
    return sorted(newer)


def rices_for(target):
    """Catalogue entries for a desktop or window manager."""
    return RICES.get(target, [])
