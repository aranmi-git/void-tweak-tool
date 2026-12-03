import json, subprocess, time
pool = {}
for topic in ["dotfiles", "rice", "ricing", "unixporn", "dotfiles-linux", "linux-rice", "linux-dotfiles", "desktop-environment"]:
    for page in range(1, 6):
        q = f"topic:{topic}+pushed:>2025-12-02+stars:>=8"
        r = subprocess.run(["gh", "api", f"search/repositories?q={q}&sort=stars&order=desc&per_page=100&page={page}",
                            "--jq", "[.items[]|{n:.full_name,s:.stargazers_count,l:(.license.spdx_id//\"none\"),p:.pushed_at[0:10],d:((.description//\"\")[0:100]),b:.default_branch,a:.archived,f:.fork}]"],
                           capture_output=True, text=True)
        try:
            items = json.loads(r.stdout or "[]")
        except json.JSONDecodeError:
            print("ERR", topic, page, r.stdout[:150]); items = []
        for it in items:
            if not it["a"] and not it["f"]:
                pool[it["n"]] = it
        time.sleep(2.2)
        if len(items) < 100:
            break
    print(topic, len(pool), flush=True)
json.dump(sorted(pool.values(), key=lambda x: -x["s"]), open("./pool.json", "w"))
