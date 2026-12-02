# ============================================================
# Void Linux Tweak Tool - dotfiles (logic)
# ============================================================
"""Starter configs, colour themes and shell/terminal setups for the real user.

Everything is written into the user's home, owned by the user, and any file that
already exists is backed up first as <file>.vtt-YYYYmmdd-HHMMSS.bak.
"""

import glob
import os
import re
import urllib.request

import dotfiles_data as data
import functions as fn

MARK = "# added by Void Linux Tweak Tool"


def read_text(path):
    """Contents of a file in the user's home ('' when missing)."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def home_path(rel, user=None):
    """Absolute path in the user's home."""
    return os.path.join(fn.user_home(user or fn.sudo_username), rel)


# ── Starter configs ──

def find_source(candidates):
    """First existing system file among candidates (globs allowed)."""
    for pattern in candidates:
        matches = sorted(fn.sys_glob(pattern)) if any(c in pattern for c in "*?[") else (
            [pattern] if os.path.isfile(fn.p(pattern)) else [])
        if matches:
            return matches[0]
    return None


def starter_status(program, user=None):
    """(package installed, [(source or None, destination, exists, executable)])."""
    package, files = data.STARTERS[program]
    rows = []
    for candidates, dest, executable in files:
        target = home_path(dest, user)
        rows.append((find_source(candidates), target, os.path.exists(target), executable))
    return fn.is_installed(package), rows


def add_hook_text(text, rel_dest):
    """Append the wallpaper line for this config file (once)."""
    line = data.WALLPAPER_HOOKS.get(rel_dest)
    if not line or line in text:
        return text
    return text.rstrip("\n") + f"\n\n{MARK}: wallpaper\n{line}\n"


def copy_starter(program, wallpaper_hook=True, user=None):
    """Copy a program's default config into ~/.config. Returns list of written paths."""
    _installed, rows = starter_status(program, user)
    written = []
    _package, files = data.STARTERS[program]
    for (src, target, _exists, executable), (_cands, rel_dest, _x) in zip(rows, files, strict=True):
        if not src:
            continue
        text = fn.read_file(src)
        if wallpaper_hook:
            text = add_hook_text(text, rel_dest)
        fn.write_user_file(target, text, user, mode=0o755 if executable else None)
        written.append(target)
    return written


# ── Colour themes ──

def scheme_apps(scheme):
    """Apps a scheme provides files for."""
    return list(data.SCHEMES[scheme][1])


def download(url, timeout=30):
    """Text of a theme file."""
    req = urllib.request.Request(url, headers={"User-Agent": "void-tweak-tool"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def ensure_line(path, line, pattern=None, top=False, user=None):
    """Make sure `line` is in the file (replacing a line matching `pattern`). Creates the file."""
    lines = read_text(path).splitlines()
    if line in lines:
        return False
    if pattern:
        regex = re.compile(pattern)
        for index, existing in enumerate(lines):
            if regex.match(existing):
                lines[index] = line
                fn.write_user_file(path, "\n".join(lines) + "\n", user)
                return True
    if top:
        lines = [line] + lines
    else:
        lines.append(line)
    fn.write_user_file(path, "\n".join(lines).strip("\n") + "\n", user)
    return True


def foot_colors_only(text):
    """Keep only the colour and cursor sections of a foot config."""
    keep, out = False, []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            keep = stripped.startswith("[colors") or stripped == "[cursor]"
        if keep:
            out.append(line)
    return "\n".join(out) + "\n" if out else text


def alacritty_import(config_text, theme_path):
    """Return alacritty.toml text that imports theme_path (alacritty ≥ 0.14 keeps import under [general])."""
    entry = f'"{theme_path}"'
    if theme_path in config_text:
        return config_text
    lines = config_text.splitlines()
    for index, line in enumerate(lines):
        if re.match(r"^\s*import\s*=\s*\[", line):
            if line.rstrip().endswith("]"):
                inner = line.split("[", 1)[1].rsplit("]", 1)[0].strip()
                lines[index] = f"import = [{inner + ', ' if inner else ''}{entry}]"
            else:
                lines.insert(index + 1, f"    {entry},")
            return "\n".join(lines) + "\n"
    for index, line in enumerate(lines):
        if line.strip() == "[general]":
            lines.insert(index + 1, f"import = [{entry}]")
            return "\n".join(lines) + "\n"
    return f"[general]\nimport = [{entry}]\n\n" + config_text


def install_theme_files(scheme, app, texts, user=None):
    """Write one app's theme files and hook them into its config. Returns a note for the summary."""
    slug = re.sub(r"[^a-z0-9]+", "-", scheme.lower()).strip("-")
    text = "\n".join(texts)
    header = f"# {scheme} — installed by Void Linux Tweak Tool\n"
    if app == "alacritty":
        theme = home_path(".config/alacritty/themes/vtt-theme.toml", user)
        fn.write_user_file(theme, header + text, user, backup=False)
        cfg = home_path(".config/alacritty/alacritty.toml", user)
        current = read_text(cfg)
        new = alacritty_import(current, theme)
        if new != current:
            fn.write_user_file(cfg, new, user)
        return "Alacritty reloads it right away."
    if app == "kitty":
        fn.write_user_file(home_path(".config/kitty/vtt-theme.conf", user), header + text, user, backup=False)
        ensure_line(home_path(".config/kitty/kitty.conf", user), "include vtt-theme.conf", user=user)
        return "kitty: press ctrl+shift+F5 to reload."
    if app == "foot":
        theme = home_path(".config/foot/vtt-theme.ini", user)
        fn.write_user_file(theme, header + foot_colors_only(text), user, backup=False)
        ensure_line(home_path(".config/foot/foot.ini", user), f"include={theme}", pattern=r"^include=.*vtt-theme",
                    top=True, user=user)
        return "foot: open a new window."
    if app == "btop":
        fn.write_user_file(home_path(".config/btop/themes/vtt.theme", user), header + text, user, backup=False)
        ensure_line(home_path(".config/btop/btop.conf", user), 'color_theme = "vtt"', pattern=r"^\s*color_theme\s*=",
                    user=user)
        return "btop: restart it."
    if app == "rofi":
        fn.write_user_file(home_path(".local/share/rofi/themes/vtt-theme.rasi", user),
                           "/* " + header.strip("# \n") + " */\n" + text, user, backup=False)
        ensure_line(home_path(".config/rofi/config.rasi", user), '@theme "vtt-theme"', pattern=r"^\s*@theme\s",
                    user=user)
        return "rofi: used on next launch."
    if app == "dunst":
        fn.write_user_file(home_path(".config/dunst/dunstrc.d/90-vtt-theme.conf", user), header + text, user,
                           backup=False)
        fn.run_as_user(["pkill", "-x", "dunst"], user)
        return "dunst: restarted (it starts again with the next notification)."
    if app == "zathura":
        fn.write_user_file(home_path(".config/zathura/vtt-theme", user), header + text, user, backup=False)
        ensure_line(home_path(".config/zathura/zathurarc", user), "include vtt-theme", user=user)
        return "zathura: used on next launch."
    if app == "xfce4-terminal":
        fn.write_user_file(home_path(f".local/share/xfce4/terminal/colorschemes/vtt-{slug}.theme", user),
                           text, user, backup=False)
        return "Xfce Terminal: choose it in Preferences → Colors → Presets."
    raise ValueError(app)


def apply_theme(scheme, apps, user=None):
    """Download and install a scheme for the given apps. Returns [(app, ok, note)]."""
    results = []
    sources = data.SCHEMES[scheme][1]
    for app in apps:
        try:
            texts = [download(url) for url in sources[app]]
            note = install_theme_files(scheme, app, texts, user)
            results.append((app, True, note))
        except Exception as err:  # network error or unexpected file: report, keep going
            fn.log_error(f"theme {scheme}/{app}: {err}")
            results.append((app, False, str(err)))
    return results


# ── Shell and terminal ──

def bash_steps_python(user=None):
    """Install the bash snippet and source it from ~/.bashrc."""
    snippet = home_path(".config/void-tweak-tool/bashrc.sh", user)
    with open(os.path.join(fn.DATA_DIR, "bashrc-vtt.sh"), encoding="utf-8") as handle:
        fn.write_user_file(snippet, handle.read(), user)
    ensure_line(home_path(".bashrc", user), f"[ -f {snippet} ] && . {snippet}  # void-tweak-tool", user=user)
    return snippet


def fish_install(user=None):
    """Install the fish conf.d snippet."""
    path = home_path(".config/fish/conf.d/vtt.fish", user)
    with open(os.path.join(fn.DATA_DIR, "vtt.fish"), encoding="utf-8") as handle:
        fn.write_user_file(path, handle.read(), user)
    return path


STARSHIP_FALLBACK = ["bracketed-segments", "catppuccin-powerline", "gruvbox-rainbow", "jetpack", "nerd-font-symbols",
                     "no-empty-icons", "no-nerd-font", "no-runtime-versions", "pastel-powerline",
                     "plain-text-symbols", "pure-preset", "tokyo-night"]


def starship_presets():
    """Preset names from the installed starship, or a known list."""
    out = fn.output(["starship", "preset", "--list"]) if fn.which("starship") else ""
    names = [x.strip() for x in out.splitlines() if x.strip()]
    return names or STARSHIP_FALLBACK


def starship_apply(preset, user=None):
    """Write ~/.config/starship.toml from a preset and make sure shells load starship."""
    target = home_path(".config/starship.toml", user)
    if os.path.isfile(target):
        fn.write_user_file(target, read_text(target), user)  # creates the backup
    os.makedirs(os.path.dirname(target), exist_ok=True)
    fn.chown_to_user(os.path.dirname(target), user)
    rc, out = fn.run_as_user(["starship", "preset", preset, "-o", target], user)
    if rc != 0:
        raise RuntimeError(out or "starship preset failed")
    zshrc = home_path(".zshrc", user)
    if os.path.isfile(zshrc) and "starship init" not in read_text(zshrc):
        ensure_line(zshrc, 'command -v starship >/dev/null && eval "$(starship init zsh)"  # void-tweak-tool',
                    user=user)
    bashrc = home_path(".bashrc", user)
    if "starship init" not in read_text(bashrc) and "void-tweak-tool/bashrc.sh" not in read_text(bashrc):
        ensure_line(bashrc, 'command -v starship >/dev/null && eval "$(starship init bash)"  # void-tweak-tool',
                    user=user)
    return target


def fastfetch_presets():
    """{name: path} of the presets fastfetch ships."""
    found = {}
    for path in sorted(fn.sys_glob("/usr/share/fastfetch/presets/**/*.jsonc") +
                       fn.sys_glob("/usr/share/fastfetch/presets/*.jsonc")):
        name = os.path.relpath(path, "/usr/share/fastfetch/presets")[:-6]
        found[name] = path
    return found


def fastfetch_apply(preset_path, user=None):
    """Copy a fastfetch preset to ~/.config/fastfetch/config.jsonc."""
    target = home_path(".config/fastfetch/config.jsonc", user)
    fn.write_user_file(target, fn.read_file(preset_path), user)
    return target


def fastfetch_preview(preset_path, user=None):
    """fastfetch output for a preset, as plain text."""
    rc, out = fn.run_as_user(["fastfetch", "--pipe", "-c", preset_path], user, timeout=20)
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", out) if out else f"fastfetch exited with {rc}"


NVIM_STARTERS = {
    "kickstart.nvim": ("https://github.com/nvim-lua/kickstart.nvim.git", "MIT", False),
    "LazyVim": ("https://github.com/LazyVim/starter.git", "Apache-2.0", True),
}
NVIM_DEPS = ["neovim", "git", "gcc", "make", "unzip", "curl", "ripgrep", "fd", "xclip", "wl-clipboard"]


def nvim_steps(name, user=None):
    """Back up any Neovim setup, then clone a starter config as the user."""
    url, _lic, drop_git = NVIM_STARTERS[name]
    user = user or fn.sudo_username
    home_dir = fn.user_home(user)
    as_user = f"runuser -u {fn.shell_quote(user)} --"
    stamp = "$(date +%Y%m%d-%H%M%S)"
    moves = [f"for d in {home_dir}/.config/nvim {home_dir}/.local/share/nvim {home_dir}/.local/state/nvim "
             f"{home_dir}/.cache/nvim; do [ -e \"$d\" ] && mv \"$d\" \"$d.vtt-{stamp}.bak\" && "
             "echo \"backed up $d\"; done; true"]
    steps = [("Install Neovim and the tools starter configs expect", [fn.xi(NVIM_DEPS)]),
             ("Back up your current Neovim config and data", moves),
             (f"Clone {name}", [f"{as_user} git clone --depth 1 {url} {home_dir}/.config/nvim"])]
    if drop_git:
        steps.append(("Make it your own (remove the starter's git history)",
                      [f"rm -rf {home_dir}/.config/nvim/.git"]))
    steps.append(("Done", ["echo 'Start nvim: plugins install on the first run.'"]))
    return steps


def tmux_steps(user=None):
    """Oh my tmux! installed the XDG way described in its README."""
    user = user or fn.sudo_username
    home_dir = fn.user_home(user)
    as_user = f"runuser -u {fn.shell_quote(user)} --"
    repo = f"{home_dir}/.local/share/oh-my-tmux"
    upstream = "https://github.com/gpakosz/.tmux.git"
    conf = f"{home_dir}/.config/tmux"
    return [
        ("Install tmux and git", [fn.xi(["tmux", "git"])]),
        ("Get Oh my tmux!", [f"[ -d {repo}/.git ] && {as_user} git -C {repo} pull --ff-only || "
                             f"{as_user} git clone --single-branch --depth 1 {upstream} {repo}"]),
        ("Link the configuration", [
            f"{as_user} mkdir -p {conf}",
            f"[ -e {conf}/tmux.conf ] && [ ! -L {conf}/tmux.conf ] && "
            f"mv {conf}/tmux.conf {conf}/tmux.conf.vtt-$(date +%Y%m%d-%H%M%S).bak; true",
            f"{as_user} ln -sf {repo}/.tmux.conf {conf}/tmux.conf",
            f"[ -e {conf}/tmux.conf.local ] || {as_user} cp {repo}/.tmux.conf.local {conf}/tmux.conf.local",
            "echo 'Customise ~/.config/tmux/tmux.conf.local, never tmux.conf.'",
        ]),
    ]


def list_user_backups(user=None):
    """Backups this page created in the user's home."""
    home_dir = fn.user_home(user or fn.sudo_username)
    found = glob.glob(os.path.join(home_dir, ".*.vtt-*.bak")) + glob.glob(
        os.path.join(home_dir, ".config", "**", "*.vtt-*.bak"), recursive=True)
    return sorted(found)
