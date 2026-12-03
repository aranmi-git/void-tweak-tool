#!/bin/sh
# Void Linux Tweak Tool installer
#
#   curl -fsSL https://raw.githubusercontent.com/aranmi-git/void-tweak-tool/main/install.sh | sudo sh
#   sudo ./install.sh              (from a git clone)
#   sudo ./install.sh --uninstall
#
# Options:
#   --uninstall        remove Void Linux Tweak Tool
#   --branch NAME      install another branch or tag (default: main)
#   --no-deps          do not install dependencies with xbps
#   --no-services      do not enable dbus and polkitd

set -eu

REPO="aranmi-git/void-tweak-tool"
BRANCH="main"
ACTION="install"
DEPS=1
SERVICES=1
PREFIX="${PREFIX:-/usr}"
DEPENDENCIES="python3 python3-gobject gtk4 polkit pciutils xdg-utils make"

if [ -t 1 ]; then
    GREEN=$(printf '\033[32m'); CYAN=$(printf '\033[36m'); RED=$(printf '\033[31m')
    YELLOW=$(printf '\033[33m'); RESET=$(printf '\033[0m')
else
    GREEN=""; CYAN=""; RED=""; YELLOW=""; RESET=""
fi
header()  { printf '\n%s==> %s%s\n' "$CYAN" "$*" "$RESET"; }
info()    { printf '    %s\n' "$*"; }
success() { printf '%s[ OK ]%s %s\n' "$GREEN" "$RESET" "$*"; }
warn()    { printf '%s[WARN]%s %s\n' "$YELLOW" "$RESET" "$*"; }
error()   { printf '%s[FAIL]%s %s\n' "$RED" "$RESET" "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case "$1" in
        --uninstall) ACTION="uninstall" ;;
        --branch) shift; BRANCH="${1:-}"; [ -n "$BRANCH" ] || error "--branch needs a name" ;;
        --no-deps) DEPS=0 ;;
        --no-services) SERVICES=0 ;;
        -h|--help) sed -n '2,15p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) error "unknown option: $1 (try --help)" ;;
    esac
    shift
done

[ "$(id -u)" = 0 ] || error "run as root, e.g.: curl -fsSL https://raw.githubusercontent.com/$REPO/main/install.sh | sudo sh"

# ── Uninstall ──────────────────────────────────────────────
if [ "$ACTION" = "uninstall" ]; then
    header "Removing Void Linux Tweak Tool"
    rm -rf "$PREFIX/share/void-tweak-tool" "$PREFIX/libexec/void-tweak-tool"
    rm -f "$PREFIX/share/backgrounds/void-tweak-tool"
    rm -f "$PREFIX/bin/void-tweak-tool" "$PREFIX/bin/vtt" \
          "$PREFIX/share/applications/void-tweak-tool.desktop" \
          "$PREFIX/share/polkit-1/actions/org.voidtweaktool.pkexec.policy" \
          "$PREFIX/share/icons/hicolor/scalable/apps/void-tweak-tool.svg"
    command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" || true
    success "removed (backups *.vtt-*.bak, downloaded wallpaper packs in /usr/share/backgrounds and"
    info "/var/log/void-tweak-tool were left alone)"
    exit 0
fi

# ── Checks ─────────────────────────────────────────────────
header "Checking the system"
if grep -q '^ID="\{0,1\}void"\{0,1\}$' /etc/os-release 2>/dev/null; then
    success "Void Linux detected"
else
    warn "this does not look like Void Linux; continuing, but the tool expects xbps and runit"
fi

# ── Dependencies ───────────────────────────────────────────
if [ "$DEPS" = 1 ]; then
    header "Installing dependencies: $DEPENDENCIES"
    if command -v xbps-install >/dev/null; then
        # xbps refuses to install anything while xbps itself is outdated
        xbps-install -Sy xbps >/dev/null 2>&1 || true
        # shellcheck disable=SC2086
        xbps-install -Sy $DEPENDENCIES
        success "dependencies installed"
    else
        warn "xbps-install not found; install these yourself: $DEPENDENCIES"
    fi
fi

# ── Source: local clone or download ────────────────────────
SCRIPT_DIR=""
case "$0" in
    */install.sh|install.sh) SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd) ;;
esac

TMP=""
cleanup() { [ -n "$TMP" ] && rm -rf "$TMP"; }
trap cleanup EXIT INT TERM

if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/Makefile" ] && [ -d "$SCRIPT_DIR/usr/share/void-tweak-tool" ]; then
    header "Using the local copy in $SCRIPT_DIR"
    SRC="$SCRIPT_DIR"
else
    URL="https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz"
    case "$BRANCH" in v[0-9]*) URL="https://github.com/$REPO/archive/refs/tags/$BRANCH.tar.gz" ;; esac
    header "Downloading $REPO ($BRANCH)"
    TMP=$(mktemp -d)
    if command -v curl >/dev/null; then
        curl -fsSL "$URL" -o "$TMP/src.tar.gz" || error "download failed: $URL"
    elif command -v wget >/dev/null; then
        wget -qO "$TMP/src.tar.gz" "$URL" || error "download failed: $URL"
    else
        error "need curl or wget to download (xbps-install -S curl)"
    fi
    tar xzf "$TMP/src.tar.gz" -C "$TMP"
    SRC=$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -n 1)
    [ -f "$SRC/Makefile" ] || error "downloaded archive does not look right"
    success "downloaded"
fi

# ── Install ────────────────────────────────────────────────
header "Installing to $PREFIX"
command -v make >/dev/null || error "make is missing (xbps-install -S make)"
make -C "$SRC" install PREFIX="$PREFIX" >/dev/null
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" || true
success "files installed"
info "$PREFIX/bin/void-tweak-tool (also: vtt)"
info "$PREFIX/share/void-tweak-tool/"

# ── Services ───────────────────────────────────────────────
if [ "$SERVICES" = 1 ] && [ -d /etc/sv ]; then
    header "Checking the services the launcher needs"
    SVDIR=/var/service
    [ -d "$SVDIR" ] || SVDIR=/etc/runit/runsvdir/default
    for svc in dbus polkitd; do
        if [ ! -d "/etc/sv/$svc" ]; then
            warn "$svc is not installed"
        elif [ -e "$SVDIR/$svc" ]; then
            success "$svc already enabled"
        else
            ln -s "/etc/sv/$svc" "$SVDIR/"
            success "$svc enabled"
        fi
    done
fi

header "Done"
info "Start it from your menu (System → Void Linux Tweak Tool) or run: void-tweak-tool"
info "A polkit agent must run in your session for the password prompt."
info "Full desktops have one; on a window manager install polkit-gnome or lxqt-policykit and autostart it."
info "Uninstall: curl -fsSL https://raw.githubusercontent.com/$REPO/main/install.sh | sudo sh -s -- --uninstall"
