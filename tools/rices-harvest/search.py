import json, subprocess, time, sys
SINCE = "2025-12-02"
TARGETS = {
 "xfce": ["xfce dotfiles", "xfce rice", "topic:xfce"],
 "plasma": ["kde plasma dotfiles", "kde rice", "plasma rice"],
 "gnome": ["gnome dotfiles", "gnome rice", "topic:gnome-rice"],
 "mate": ["mate desktop dotfiles", "mate rice"],
 "cinnamon": ["cinnamon dotfiles", "cinnamon rice"],
 "lxqt": ["lxqt dotfiles", "lxqt rice"],
 "lxde": ["lxde dotfiles", "lxde openbox rice"],
 "budgie": ["budgie dotfiles", "budgie rice"],
 "enlightenment": ["enlightenment dotfiles", "enlightenment rice"],
 "i3": ["i3 dotfiles", "i3wm rice", "topic:i3wm"],
 "bspwm": ["bspwm dotfiles", "bspwm rice", "topic:bspwm"],
 "openbox": ["openbox dotfiles", "openbox rice", "topic:openbox"],
 "awesome": ["awesomewm dotfiles", "awesome wm rice", "topic:awesomewm"],
 "qtile": ["qtile dotfiles", "qtile rice", "topic:qtile"],
 "herbstluftwm": ["herbstluftwm dotfiles", "herbstluftwm"],
 "sway": ["sway dotfiles", "swaywm rice", "topic:sway"],
 "niri": ["niri dotfiles", "niri rice", "topic:niri"],
 "river": ["river wm dotfiles", "riverwm", "topic:river-wm"],
 "labwc": ["labwc dotfiles", "labwc"],
 "wayfire": ["wayfire dotfiles", "wayfire rice"],
}
out = {}
for target, queries in TARGETS.items():
    seen = {}
    for q in queries:
        query = f"{q} pushed:>{SINCE}".replace(" ", "+")
        res = subprocess.run(["gh", "api", f"search/repositories?q={query}&sort=stars&order=desc&per_page=20",
                              "--jq", "[.items[]|{n:.full_name,s:.stargazers_count,l:(.license.spdx_id//\"none\"),p:.pushed_at[0:10],d:((.description//\"\")[0:100]),b:.default_branch,a:.archived,f:.fork}]"],
                             capture_output=True, text=True)
        try:
            for item in json.loads(res.stdout or "[]"):
                if not item["a"] and not item["f"]:
                    seen[item["n"]] = item
        except json.JSONDecodeError:
            print("ERR", target, q, res.stdout[:200], res.stderr[:200], file=sys.stderr)
        time.sleep(2.3)
    out[target] = sorted(seen.values(), key=lambda x: -x["s"])
    print(target, len(out[target]), [f"{x['n']}:{x['s']}" for x in out[target][:6]], flush=True)
json.dump(out, open("./candidates.json", "w"), indent=1)
