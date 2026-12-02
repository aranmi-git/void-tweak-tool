#!/bin/sh
# Renders the Void Linux Tweak Tool original wallpapers (needs ImageMagick and rsvg-convert).
# The logo is from Void's void-artwork package (public domain); the wallpapers are CC0.
# usage: tools/make-wallpapers.sh [outdir]
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
out=${1:-$here/usr/share/void-tweak-tool/wallpapers/vtt-originals}
logo=$here/data/wallpapers-src/void-logo-notext.svg
mkdir -p "$out"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
rsvg-convert -w 1040 "$logo" -o "$tmp/logo.png"

# name  background-top  background-bottom  logo  rings
while read -r name top bottom fg ring; do
    [ -n "$name" ] || continue
    convert "$tmp/logo.png" -fill "$fg" -colorize 100 "$tmp/logo_c.png"
    convert -size 3840x2160 "gradient:$top-$bottom" \
        \( -size 3840x2160 xc:none -stroke "$ring" -strokewidth 4 -fill none \
           -draw "circle 1920,1080 1920,280" -draw "circle 1920,1080 1920,80" \
           -channel A -evaluate multiply 0.25 +channel \) -composite \
        "$tmp/logo_c.png" -gravity center -composite \
        -quality 92 "$out/vtt-$name.jpg"
    echo "vtt-$name.jpg"
done <<'LIST'
void-green          #0f1a14 #1f3b2b #478061 #abc2ab
void-green-light    #e9f1ec #c9ddd0 #478061 #2f6b48
catppuccin-mocha    #11111b #1e1e2e #a6e3a1 #cba6f7
catppuccin-latte    #eff1f5 #dce0e8 #40a02b #8839ef
dracula             #191a21 #282a36 #bd93f9 #ff79c6
nord                #2e3440 #3b4252 #88c0d0 #81a1c1
gruvbox             #1d2021 #282828 #b8bb26 #fabd2f
tokyo-night         #16161e #1a1b26 #7aa2f7 #bb9af7
rose-pine           #191724 #1f1d2e #ebbcba #c4a7e7
rose-pine-dawn      #faf4ed #f2e9e1 #d7827e #907aa9
everforest          #232a2e #2d353b #a7c080 #83c092
LIST
