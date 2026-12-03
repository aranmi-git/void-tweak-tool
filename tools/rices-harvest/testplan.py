import json, os, subprocess, sys
sys.path.insert(0, "../../usr/share/void-tweak-tool")
import rices
from rices_data import RICES
def files(repo):
    d = "repos/" + repo.replace("/", "__", 1)
    if not os.path.isdir(d):
        subprocess.run(["timeout", "90", "git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout", f"https://github.com/{repo}", d])
    return subprocess.run(["git", "-C", d, "ls-tree", "-r", "--name-only", "HEAD"], capture_output=True, text=True).stdout.splitlines()
report = {}
for target, rows in RICES.items():
    for row in rows:
        repo = row["repo"]
        if repo in rices.VOID_INSTALLERS:
            print(f"{target:12} {repo:42} → own Void installer"); continue
        p = rices.plan_from_files(files(repo), target, repo, "/home/u", "/co")
        cfg = sorted({d.split("/")[4] for _s, d in p["copies"] if d.startswith("/home/u/.config/")})
        other = sorted({d.replace("/home/u/", "~/") for _s, d in p["copies"] if not d.startswith("/home/u/.config/")})
        has_target = target in [] or any(c == rices.TARGETS[target]["app_dir"] or c.startswith(rices.TARGETS[target]["app_dir"]) for c in cfg) or p["dconf"] or any("themes" in o or "icons" in o or "look-and-feel" in o or "color-schemes" in o or "aurorae" in o for o in other)
        flag = "OK " if has_target else "?? "
        print(f"{flag}{target:12} {repo:42} cfg={len(cfg)} [{', '.join(cfg[:9])}{'…' if len(cfg)>9 else ''}] other={len(other)} dconf={len(p['dconf'])} pk={p['packages'][:6]}")
        report[f"{target}:{repo}"] = {"cfg": cfg, "other": other[:20], "warn": p["warnings"], "pk": p["packages"]}
json.dump(report, open("planreport.json", "w"), indent=1)
