"""Fetch every shard of the pinned revision, two at a time, and check each SHA-256 against the repository's LFS record. Resumable."""
import concurrent.futures, hashlib, json, os, subprocess, sys, urllib.request
REV = "8c5285259fdbf3218bf2582de9775dd1378f520b"; R = "Lichess/chess-position-evaluations"
os.chdir(sys.argv[1])
tree = json.load(urllib.request.urlopen(f"https://huggingface.co/api/datasets/{R}/tree/{REV}/data"))
json.dump(tree, open("tree.json", "w"))
def get(x):
    f, want = os.path.basename(x["path"]), x["lfs"]["oid"]
    if not (os.path.exists(f) and os.path.getsize(f) == x["size"]):
        subprocess.run(["curl", "-sSfL", "--retry", "8", "--retry-delay", "5", "-C", "-", "-o", f, f"https://huggingface.co/datasets/{R}/resolve/{REV}/{x['path']}"], check=True)
    h = hashlib.sha256()
    with open(f, "rb") as g:
        while b := g.read(1 << 24): h.update(b)
    ok = h.hexdigest() == want and os.path.getsize(f) == x["size"]
    print(want, x["size"], f, "ok" if ok else "BAD", flush=True)
    return ok
with concurrent.futures.ThreadPoolExecutor(2) as e: r = list(e.map(get, sorted(tree, key=lambda x: x["path"])))
print("shards", len(r), "verified", sum(r), "bytes", sum(x["size"] for x in tree)); sys.exit(not all(r))
