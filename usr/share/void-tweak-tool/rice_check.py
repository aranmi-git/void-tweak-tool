# ============================================================
# Void Linux Tweak Tool - rice compatibility check
# ============================================================
"""Read what a rice's window-manager config starts and points at, before anything is copied.

Most rices are written on Arch. Copied as-is they often start a black screen with a cursor:
the bar, wallpaper or helpers they launch are not installed, live at Arch paths, need systemd,
or need SwayFX instead of Sway. This module finds those problems and, where it is safe,
fixes them:

* programs the config starts      -> Void packages to install (or a clear "missing" list)
* SwayFX-only options in a Sway rice -> install swayfx instead of sway
* Arch-only paths (/usr/lib/polkit-gnome/…) and @sysconfdir@ -> rewritten
* systemctl lines                 -> commented out (Void uses runit)
* scripts and wallpapers the config expects in ~/bin, ~/pictures… -> copied there from the rice
* a wallpaper that does not exist  -> the VTT wallpaper (Wallpapers page) is used instead
"""

import os
import re
import shlex

import functions as fn

# program name -> Void package, where the two differ (or where it is worth being explicit)
BIN2PKG = {
    "waybar": "Waybar", "nm-applet": "network-manager-applet", "blueman-applet": "blueman",
    "swaync": "SwayNotificationCenter", "swaync-client": "SwayNotificationCenter", "swayosd-server": "SwayOSD",
    "swayosd-client": "SwayOSD", "notify-send": "libnotify", "polkit-gnome-authentication-agent-1": "polkit-gnome",
    "thunar": "Thunar", "wl-copy": "wl-clipboard", "wl-paste": "wl-clipboard", "qs": "quickshell",
    "polybar-msg": "polybar",
    "quickshell": "quickshell", "pactl": "pulseaudio-utils", "wpctl": "wireplumber", "mpdris2": "mpDris2",
    "copyq": "CopyQ", "gnome-keyring-daemon": "gnome-keyring", "dunstify": "dunst", "footclient": "foot",
    "swaymsg": "sway", "i3-msg": "i3", "bspc": "bspwm", "herbstclient": "herbstluftwm", "riverctl": "river",
    "rivertile": "river", "swww-daemon": "swww", "kdeconnect-indicator": "kdeconnect", "kdeconnectd": "kdeconnect",
    "xdg-user-dirs-update": "xdg-user-dirs", "dbus-update-activation-environment": "dbus", "gsettings": "glib",
    "killall": "psmisc", "pkill": "procps-ng", "xfce4-power-manager": "xfce4-power-manager",
    "lxqt-policykit-agent": "lxqt-policykit", "mate-polkit": "mate-polkit", "xfce-polkit": "xfce-polkit",
    "wezterm": "wezterm", "kitty": "kitty", "alacritty": "alacritty", "ghostty": "ghostty",
}
# programs Void does not have (with a hint)
NOT_ON_VOID = {
    "hyprpaper": "Hyprland's wallpaper tool (use swaybg or swww)", "hyprctl": "Hyprland", "hyprlock": "Hyprland",
    "hypridle": "Hyprland", "ags": "AGS (not packaged for Void)", "nwg-panel": "not packaged for Void",
    "greenclip": "not packaged for Void", "lxpolkit": "use lxqt-policykit or polkit-gnome",
}
SHELL_WORDS = {"sh", "bash", "zsh", "dash", "exec", "export", "eval", "env", "source", ".", "sleep", "if", "then",
               "fi", "for", "do", "done", "while", "test", "[", "[[", "echo", "printf", "cd", "wait", "true", "false",
               "setsid", "nohup", "command", "pgrep", "pidof", "local", "set", "unset", "case", "esac", "else",
               "elif", "trap", "read", "shift", "return", "exit", "systemctl", "systemd-run", "--no-startup-id",
               "riverctl", "swaymsg", "i3-msg", "bspc", "herbstclient", "xrdb", "xsetroot", "xset", "setxkbmap",
               "xrandr", "mkdir", "rm", "cp", "mv", "ln", "cat", "grep", "sed", "awk", "kill"}
SWAYFX = re.compile(r"^\s*(blur\w*|corner_radius|shadows\w*|default_dim_inactive|dim_inactive\w*|layer_effects|"
                    r"titlebar_separator|scratchpad_minimize|smart_corner_radius)\b", re.M)
ARCH_PATHS = {
    "/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1": "/usr/libexec/polkit-gnome-authentication-agent-1",
    "/usr/lib/polkit-kde-authentication-agent-1": "/usr/libexec/polkit-kde-authentication-agent-1",
    "/usr/lib/xfce-polkit/xfce-polkit": "/usr/libexec/xfce-polkit",
    "/usr/lib/mate-polkit/polkit-mate-authentication-agent-1": "/usr/libexec/polkit-mate-authentication-agent-1",
    "@sysconfdir@": "/etc",
}
WALL = "~/.local/share/void-tweak-tool/wallpaper"

# where each window manager starts programs from (relative to ~/.config)
START_FILES = {
    "sway": [r"^sway/config$", r"^sway/config\.d/", r"^sway/(autostart|startup)"],
    "i3": [r"^i3/config$", r"^i3/config\.d/", r"^i3/(autostart|startup)"],
    "bspwm": [r"^bspwm/bspwmrc$", r"(^|/)sxhkdrc$", r"^bspwm/(autostart|startup)[^/]*$"],
    "niri": [r"^niri/[^/]*\.kdl$"], "river": [r"^river/init$"],
    "labwc": [r"^labwc/autostart$", r"^labwc/rc\.xml$"], "openbox": [r"^openbox/autostart(\.sh)?$"],
    "herbstluftwm": [r"^herbstluftwm/autostart$"], "awesome": [r"^awesome/(rc|autostart)\.lua$", r"^awesome/autostart"],
    "qtile": [r"^qtile/config\.py$", r"^qtile/autostart(\.sh)?$"],
    "wayfire": [r"^wayfire\.ini$", r"^wayfire/wayfire\.ini$"],
}
EXEC_PATTERNS = [
    re.compile(r"^\s*(?:exec|exec_always)\s+(?:--no-startup-id\s+)?(.+)$"),            # sway / i3
    re.compile(r'^\s*spawn-at-startup\s+(.+)$'),                                        # niri
    re.compile(r'^\s*spawn-sh-at-startup\s+"(.+)"\s*$'),                                # niri
    re.compile(r'^\s*riverctl\s+spawn\s+["\']?(.+?)["\']?\s*$'),                        # river
    re.compile(r'^\s*[\w-]+\s*=\s*(.+)$'),                                              # wayfire [autostart]
    re.compile(r'(?:awful\.spawn(?:\.with_shell|\.once|\.easy_async_with_shell)?|spawn|run_once)\(\s*["\'](.+?)["\']'),
    re.compile(r'(?:subprocess\.(?:Popen|run|call))\(\s*\[\s*["\']([^"\']+)["\']'),
]
SHELL_FILES = re.compile(r"(bspwmrc|autostart(\.sh)?|init|\.sh)$")
WALLPAPER_CMD = re.compile(r"(?:output\s+\S+\s+(?:bg|background)\s+|swaybg\s+(?:.*?\s)?-i\s+|feh\s+--bg-\w+\s+|"
                           r"swww\s+img\s+|xwallpaper\s+--\w+\s+|nitrogen\s+--set-\w+\s+)([\"']?)([^\s\"']+)\1")


def _expand(path, home):
    return re.sub(r"^(~|\$HOME|\$\{HOME\})", home, path)


def _first_program(command):
    """Program a command line starts (skipping env assignments, sh -c wrappers handled by caller)."""
    try:
        words = shlex.split(command, comments=True)
    except ValueError:
        words = command.split()
    for word in words:
        if "=" in word and not word.startswith(("/", "~", "$")):
            continue  # VAR=value
        if word in ("--no-startup-id", "exec", "setsid", "nohup", "env", "command", "uwsm", "app"):
            continue
        return word.strip("\"'(;&")
    return ""


def _commands(path, rel, text):
    """Command lines started by a config file."""
    found = []
    is_shell = bool(SHELL_FILES.search(rel)) and not rel.endswith(".kdl")
    in_autostart = False
    heredoc = None
    for line in text.splitlines():
        stripped = line.strip()
        if heredoc:  # skip the body of a here-document
            if stripped == heredoc:
                heredoc = None
            continue
        if is_shell:
            marker = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", stripped)
            if marker:
                heredoc = marker.group(1)
        if not stripped or stripped.startswith(("#", "//", "--")):
            continue
        if rel.startswith("wayfire"):
            if stripped.startswith("["):
                in_autostart = stripped == "[autostart]"
                continue
            if not in_autostart:
                continue
        matched = False
        wayfire = [EXEC_PATTERNS[4]] if rel.startswith("wayfire") else []
        for pattern in EXEC_PATTERNS[:4] + wayfire + EXEC_PATTERNS[5:]:
            match = pattern.search(line)
            if match:
                command = match.group(1)
                if rel.endswith(".kdl"):  # niri: spawn-at-startup "prog" "arg"
                    command = " ".join(re.findall(r'"([^"]*)"', command)) or command
                found.append(command)
                matched = True
                break
        if not matched and is_shell and re.search(r"&\s*$|^\s*(exec\s+)?[\w./~$-]+(\s|$)", stripped):
            if not re.match(r"^\s*(\w+=|if |fi|then|else|done|do |for |while |case |esac|function |\}|\{|"
                            r"[\w-]+\s*\(\)|bspc |herbstclient |riverctl |hc )", stripped):
                found.append(stripped.rstrip("&").strip())
    # sh -c "a; b" wrappers
    expanded = []
    for command in found:
        inner = re.match(r"""^\s*(?:ba)?sh\s+-c\s+["'](.+)["']\s*$""", command)
        if inner:
            expanded.extend(x for x in re.split(r"[;&|]+", inner.group(1)) if x.strip())
        else:
            expanded.append(command)
    return expanded


def check(the_plan, target, repo_files, checkout, home_dir):
    """Analyse a rice plan. Returns dict: packages, swap, extra_copies, patches, problems, notes, programs."""
    result = {"packages": [], "swap": None, "extra_copies": [], "patches": [], "problems": [], "notes": [],
              "programs": []}
    cfg_prefix = os.path.join(home_dir, ".config") + "/"
    copied = {dest: src for src, dest in the_plan["copies"]}
    start_res = [re.compile(x) for x in START_FILES.get(target, [])]
    start_files = []
    for src, dest in the_plan["copies"]:
        if not dest.startswith(cfg_prefix):
            continue
        rel_base = dest[len(cfg_prefix):]
        paths = [(src, rel_base)]
        if os.path.isdir(src):
            paths = []
            for dirpath, _dirs, names in os.walk(src):
                for name in names:
                    full = os.path.join(dirpath, name)
                    paths.append((full, os.path.join(rel_base, os.path.relpath(full, src))))
        for full, rel in paths:
            if any(r.search(rel) for r in start_res) and os.path.isfile(full) and os.path.getsize(full) < 400_000:
                start_files.append((full, rel))
    repo_by_name = {}
    for f in repo_files:
        repo_by_name.setdefault(os.path.basename(f), []).append(f)

    def provided_by_rice(abs_path):
        """Is abs_path inside something being copied? Or can the rice supply it?"""
        for dest in copied:
            if abs_path == dest or abs_path.startswith(dest + "/"):
                return "copied"
        candidates = repo_by_name.get(os.path.basename(abs_path), [])
        if candidates:
            return os.path.join(checkout, sorted(candidates, key=len)[0])
        return None

    programs, wallpapers_missing, needs_swayfx = {}, False, False
    for full, rel in start_files:
        try:
            with open(full, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError:
            continue
        dest = os.path.join(cfg_prefix, rel)
        if target == "sway" and SWAYFX.search(text):
            needs_swayfx = True
        for old, new in ARCH_PATHS.items():
            if old in text:
                result["patches"].append((dest, old, new))
        if re.search(r"^\s*(exec(_always)?\s+)?systemctl\b", text, re.M):
            result["patches"].append((dest, "COMMENT:systemctl", ""))
        if "dbus-update-activation-environment --systemd" in text:
            result["patches"].append((dest, "dbus-update-activation-environment --systemd",
                                      "dbus-update-activation-environment"))
        for match in WALLPAPER_CMD.finditer(text):
            raw = match.group(2)
            if "$" in raw.replace("$HOME", "").replace("${HOME}", "") or raw.startswith("#"):
                continue
            path = _expand(raw, home_dir)
            if not path.startswith("/"):
                continue
            source = provided_by_rice(path)
            if source == "copied" or os.path.exists(path):
                continue
            if source:
                result["extra_copies"].append((source, path))
            else:
                result["patches"].append((dest, raw, WALL))
                wallpapers_missing = True
        defined = set(re.findall(r"^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)", text, re.M))
        defined |= set(re.findall(r"^\s*function\s+([A-Za-z_][\w-]*)", text, re.M))
        for command in _commands(full, rel, text):
            prog = _first_program(command)
            if not prog or prog in SHELL_WORDS or prog in defined or prog.startswith("-"):
                continue
            if prog.startswith("$") and not prog.startswith(("$HOME", "${HOME}")):
                continue  # a variable we cannot resolve ($term, $menu…)
            if not prog.startswith(("/", "~", "$")) and (not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.+-]*$", prog)
                                                         or prog.isupper()):
                continue  # not a program name (heredoc markers, punctuation)
            if prog.startswith(("/", "~", "$HOME", "${HOME}")):
                path = _expand(prog, home_dir)
                fixed = ARCH_PATHS.get(prog)
                if fixed:
                    programs[os.path.basename(fixed)] = "fixed path"
                    continue
                if path.startswith(home_dir):
                    source = provided_by_rice(path)
                    if source == "copied":
                        continue
                    if source:
                        result["extra_copies"].append((source, path))
                        continue
                    result["problems"].append(f"Starts {prog}, which the rice does not include.")
                    continue
                if os.path.exists(path):
                    continue
                prog = os.path.basename(path)
            programs.setdefault(prog, None)
    # resolve programs to packages
    unknown = []
    for prog in sorted(programs):
        if programs[prog] == "fixed path":
            result["packages"].append(BIN2PKG.get(prog, "polkit-gnome"))
            continue
        if prog in NOT_ON_VOID:
            result["problems"].append(f"Starts {prog}: {NOT_ON_VOID[prog]}.")
            continue
        package = BIN2PKG.get(prog)
        if not package and (fn.which(prog) or prog in result["packages"]):
            continue
        if not package and fn.repo_has(prog):
            package = prog
        if package:
            if package not in result["packages"]:
                result["packages"].append(package)
            result["programs"].append(prog)
        elif not fn.which(prog):
            unknown.append(prog)
    if unknown:
        result["notes"].append("Not found on Void, probably the author's own scripts or programs (those parts may "
                               "not work): " + ", ".join(unknown[:12]))
    if needs_swayfx:
        result["swap"] = ("sway", "swayfx")
        result["notes"].append("Uses SwayFX effects (blur, rounded corners, shadows): SwayFX is installed in place "
                               "of Sway. It reads the same config and replaces the sway package.")
    if wallpapers_missing:
        result["notes"].append("A wallpaper the rice expects is not included: your wallpaper from the Wallpapers "
                               "page is used instead.")
    if any(p[1] == "COMMENT:systemctl" for p in result["patches"]):
        result["notes"].append("systemctl lines are turned off (Void uses runit, not systemd).")
    if any(p[1] in ARCH_PATHS for p in result["patches"]):
        result["notes"].append("Arch-only paths are changed to Void's (polkit agents, @sysconfdir@).")
    if result["extra_copies"]:
        result["notes"].append(f"{len(result['extra_copies'])} script(s)/image(s) the config expects outside "
                               "~/.config are copied to where it looks for them.")
    if not start_files:
        result["problems"].append("No startup file for this desktop was found among the copied configs.")
    # de-duplicate
    result["extra_copies"] = list(dict.fromkeys(result["extra_copies"]))
    result["patches"] = list(dict.fromkeys(result["patches"]))
    return result


def verdict(result):
    """('ok'|'warn'|'bad', short text)."""
    if any("No startup file" in p for p in result["problems"]):
        return "bad", "Not usable here"
    if result["problems"]:
        return "warn", f"{len(result['problems'])} problem(s) remain"
    return "ok", "Should work on Void"


def apply_patches(patches, user=None):
    """Edit copied files in place (after the copy step). Returns list of changes made."""
    done = []
    home = os.path.realpath(fn.user_home(user))
    for path, old, new in patches:
        # we run as root: never follow a link out of the user's home (a rice could ship one)
        if not os.path.isfile(path) or os.path.islink(path) \
                or not os.path.realpath(path).startswith(home + "/"):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError:
            continue
        if old == "COMMENT:systemctl":
            updated = re.sub(r"^(\s*)((?:exec(?:_always)?\s+)?systemctl\b.*)$",
                             r"\1# (systemd, not used on Void) \2", text, flags=re.M)
        else:
            updated = text.replace(old, new)
        if updated != text:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(updated)
            fn.chown_to_user(path, user)
            done.append(f"{path}: {old if old != 'COMMENT:systemctl' else 'systemctl lines'} → "
                        f"{new or 'commented out'}")
            fn.log_info(f"rice fix: {done[-1]}")
    return done
