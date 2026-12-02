# ============================================================
# Void Linux Tweak Tool - GRUB themes (logic)
# ============================================================
"""Install a GRUB theme from its repository and switch GRUB_THEME."""

import functions as fn
from dotfiles_data import GRUB_THEMES

GRUB_DEFAULT = "/etc/default/grub"
THEME_DIR = "/boot/grub/themes"


def current_theme():
    """Value of GRUB_THEME, or ''."""
    return fn.get_kv(GRUB_DEFAULT, "GRUB_THEME") or ""


def install_steps(title):
    """Download a theme (only its folder), copy it to /boot/grub/themes and enable it."""
    _t, url, path, name, _lic = next(x for x in GRUB_THEMES if x[0] == title)
    target = f"{THEME_DIR}/{name}"
    theme_txt = f"{target}/theme.txt"
    src = "\"$tmp/repo\"" if path == "." else f"\"$tmp/repo/{path}\""
    clone = [f"git clone --quiet --depth 1 {url} \"$tmp/repo\""] if path == "." else [
        f"git clone --quiet --depth 1 --filter=blob:none --sparse {url} \"$tmp/repo\"",
        f"git -C \"$tmp/repo\" sparse-checkout set --no-cone {fn.shell_quote('/' + path + '/')}",
    ]
    expr = fn.shell_quote(f's|^#\\?GRUB_THEME=.*|GRUB_THEME="{theme_txt}"|')
    steps = []
    if not fn.which("git") and not fn.is_installed("git"):
        steps.append(("Install git", [fn.xi("git")]))
    steps += [
        (f"Download the {title} theme", ["tmp=$(mktemp -d)", "trap 'rm -rf \"$tmp\"' EXIT"] + clone + [
            f"[ -f {src}/theme.txt ] || {{ echo 'ERROR: theme.txt not found in the download'; exit 1; }}"]),
        (f"Install into {target}", [
            f"mkdir -p {THEME_DIR}", f"rm -rf {target}", f"cp -r {src} {target}",
            f"rm -rf {target}/.git {target}/screenshots {target}/.github",
        ]),
        ("Enable it in /etc/default/grub", [
            f"cp {GRUB_DEFAULT} {GRUB_DEFAULT}.vtt-$(date +%Y%m%d-%H%M%S).bak",
            f"if grep -q '^#\\?GRUB_THEME=' {GRUB_DEFAULT}; then sed -i {expr} {GRUB_DEFAULT}; "
            f"else echo 'GRUB_THEME=\"{theme_txt}\"' >> {GRUB_DEFAULT}; fi",
            f"grep '^GRUB_THEME=' {GRUB_DEFAULT}",
        ]),
        ("Update GRUB", ["update-grub"]),
    ]
    return steps


def disable_steps():
    """Go back to the plain GRUB menu."""
    return [
        ("Turn GRUB_THEME off", [
            f"cp {GRUB_DEFAULT} {GRUB_DEFAULT}.vtt-$(date +%Y%m%d-%H%M%S).bak",
            f"sed -i 's|^GRUB_THEME=|#GRUB_THEME=|' {GRUB_DEFAULT}",
        ]),
        ("Update GRUB", ["update-grub"]),
    ]
