import json, subprocess, time
found = json.load(open("code_repos.json"))
print({k: len(v) for k, v in found.items()})
allrepos = sorted({r for v in found.values() for r in v})
meta = {}
batch, length = [], 0
def flush(batch):
    q = "+".join(f"repo:{r}" for r in batch) + "+pushed:>2025-12-02+stars:>=5"
    r = subprocess.run(["gh", "api", f"search/repositories?q={q}&per_page=100",
                        "--jq", "[.items[]|{n:.full_name,s:.stargazers_count,l:(.license.spdx_id//\"none\"),p:.pushed_at[0:10],d:((.description//\"\")[0:100]),b:.default_branch,a:.archived,f:.fork}]"],
                       capture_output=True, text=True)
    try:
        for it in json.loads(r.stdout or "[]"):
            meta[it["n"]] = it
    except json.JSONDecodeError:
        print("ERR", r.stdout[:150])
    time.sleep(2.1)
for repo in allrepos:
    piece = len(repo) + 6
    if length + piece > 200:
        flush(batch); batch, length = [], 0
    batch.append(repo); length += piece
if batch:
    flush(batch)
json.dump(meta, open("code_meta.json", "w"), indent=1)
for t, repos in found.items():
    ok = sorted((meta[r] for r in repos if r in meta and not meta[r]["a"] and not meta[r]["f"]), key=lambda x: -x["s"])
    print(t, len(ok), [f"{x['n']}:{x['s']}" for x in ok[:8]])
