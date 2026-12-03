import json, os, re, subprocess, sys, concurrent.futures
SIG = {
 "xfce": r"xfce4/(panel/|xfconf/xfce-perchannel-xml/xfce4-panel\.xml$)",
 "plasma": r"(plasma-org\.kde\.plasma\.desktop-appletsrc$|look-and-feel/)",
 "gnome": r"(gnome-shell/extensions/[^/]+/metadata\.json$|gnome[^/]*\.(dconf|ini)$|dconf[^/]*/[^/]*gnome)",
 "mate": r"(mate-panel|mate[^/]*\.(dconf|ini)$|dconf[^/]*/[^/]*mate)",
 "cinnamon": r"(cinnamon/spices/|cinnamon/configs/|\.cinnamon/|cinnamon[^/]*\.(dconf|ini)$)",
 "lxqt": r"lxqt/panel\.conf$", "lxde": r"(lxpanel/LXDE|lxsession/LXDE)", "budgie": r"(budgie-desktop/|budgie[^/]*\.(dconf|ini)$|dconf[^/]*/[^/]*budgie)",
 "enlightenment": r"(^|/)\.?e/e/", "i3": r"(^|/)i3/config$", "bspwm": r"(^|/)bspwmrc$", "openbox": r"(^|/)openbox/rc\.xml$",
 "awesome": r"(^|/)awesome/rc\.lua$", "qtile": r"(^|/)qtile/config\.py$", "herbstluftwm": r"(^|/)herbstluftwm/autostart$",
 "sway": r"(^|/)sway/config$", "niri": r"(^|/)niri/[^/]*\.kdl$", "river": r"(^|/)river/init$", "labwc": r"(^|/)labwc/rc\.xml$",
 "wayfire": r"(^|/)wayfire\.ini$",
}
IMAGE_PATHS = re.compile(r"(etc/skel|airootfs|rootfs|includes\.chroot|overlay|docker|/defaults/|usr/share|/root/|"
                         r"build/|images?/|templates?/|test)", re.I)
SOFTWARE = re.compile(r"^(meson\.build|CMakeLists\.txt|Cargo\.toml|go\.mod|setup\.py|pyproject\.toml|configure\.ac|Makefile\.am|package\.json|Dockerfile)$")
# shells that cannot be installed by copying files, but ship an official Void installer
VOID_INSTALLERS = {"ilyamiro/serpantinum", "snowarch/iNiR"}
BAD_NAME = re.compile(r"(^|/)(awesome-|rofi$|jgmenu|AeroSpace|glazewm|3mux|polydock|waybox|lain$|awesome-wm-widgets|konsave|skwd-wall|Waypaper|memento|AgriMate|egg-fried|split-monitor)", re.I)
cands = json.load(open("./candidates.json"))
pool = [x for x in json.load(open("./pool.json")) if x["s"] >= 25]
print("pool", len(pool), flush=True)
os.makedirs("./repos", exist_ok=True)
tree_cache = {}
def tree(repo):
    d = "./repos/" + repo.replace("/", "__")
    if not os.path.isdir(d):
        subprocess.run(["timeout", "90", "git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
                        f"https://github.com/{repo}", d], capture_output=True)
    r = subprocess.run(["git", "-C", d, "ls-tree", "-r", "--name-only", "HEAD"], capture_output=True, text=True)
    return r.stdout.splitlines()
WM_NAMES = ("i3", "qtile", "awesome", "labwc", "niri", "sway", "river", "wayfire", "herbstluftwm", "bspwm", "openbox")
everything = {}
for items in cands.values():
    for x in items[:14]:
        everything[x["n"]] = x
for x in pool:
    everything[x["n"]] = x
code_meta = json.load(open("./code_meta.json"))
code_repos = json.load(open("./code_repos.json"))
for t, names in code_repos.items():
    for n in names:
        if n in code_meta:
            everything[n] = code_meta[n]
everything = {k: v for k, v in everything.items() if not BAD_NAME.search(k) and k.split("/")[1].lower() not in WM_NAMES}
print("repos to inspect", len(everything), flush=True)
with concurrent.futures.ThreadPoolExecutor(12) as ex:
    trees = dict(zip(everything, ex.map(tree, everything)))
json.dump({k: len(v) for k, v in trees.items()}, open("./treesizes.json", "w"))
result = {}
for target in cands:
    ranked = sorted(everything.values(), key=lambda x: -x["s"])
    good = []
    for x in ranked:
        files = trees[x["n"]]
        hits = [f for f in files if re.search(SIG[target], f) and not IMAGE_PATHS.search(f)]
        nix_only = files and sum(f.endswith(".nix") for f in files) > len(files) * 0.3
        software = any(SOFTWARE.match(f) or f in ("build.sh", "mkarchiso", "profiledef.sh") for f in files) and x["n"] not in VOID_INSTALLERS
        if hits and not nix_only and not software and x["s"] >= 5:
            x["sig"] = hits[0]; x["nfiles"] = len(files)
            good.append(x)
        if len(good) == 5:
            break
    result[target] = good
    print(f"{target:14} {len(good)}: " + ", ".join(f"{g['n']}({g['s']})" for g in good), flush=True)
json.dump(result, open("./verified.json", "w"), indent=1)
