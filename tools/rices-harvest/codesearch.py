import json, subprocess, time, urllib.parse
Q = {
 "xfce": ["filename:xfce4-panel.xml path:xfce-perchannel-xml"],
 "plasma": ["filename:plasma-org.kde.plasma.desktop-appletsrc"],
 "gnome": ['"[org/gnome/shell]" "enabled-extensions"'],
 "mate": ['"[org/mate/panel/general]"', "filename:mate-panel.dconf"],
 "cinnamon": ['"[org/cinnamon]" "enabled-applets"', "path:.cinnamon/configs"],
 "lxqt": ["filename:panel.conf path:lxqt"],
 "lxde": ["path:lxpanel/LXDE/panels"],
 "budgie": ['"[com/solus-project/budgie-panel]"'],
 "enlightenment": ["path:.e/e/config"],
 "wayfire": ["filename:wayfire.ini"],
}
found = {}
for target, queries in Q.items():
    repos = {}
    for q in queries:
        for page in (1, 2):
            r = subprocess.run(["gh", "api", f"search/code?q={urllib.parse.quote(q)}&per_page=100&page={page}",
                                "--jq", "[.items[].repository.full_name]"], capture_output=True, text=True)
            try:
                names = json.loads(r.stdout or "[]")
            except json.JSONDecodeError:
                print("ERR", target, q, r.stdout[:200]); names = []
            for n in names:
                repos[n] = 1
            time.sleep(7)
            if len(names) < 100:
                break
    found[target] = sorted(repos)
    print(target, len(found[target]), flush=True)
json.dump(found, open("./code_repos.json", "w"), indent=1)
