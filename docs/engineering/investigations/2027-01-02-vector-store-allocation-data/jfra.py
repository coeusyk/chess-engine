"""Allocation samples of a recording, by time window and allocating code.  python3 -I jfra.py LABEL [FROM_MS]"""
import collections, json, re, subprocess, sys
label, start = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0
raw = subprocess.run(["jfr", "print", "--json", "--stack-depth", "30", "--events", "jdk.ObjectAllocationSample,jdk.JVMInformation", f"jfr/{label}.jfr"], capture_output=True, text=True).stdout
ev = json.loads(raw)["recording"]["events"]
def sec(t):
    h, m, s = re.search(r"T(\d+):(\d+):([\d.]+)", t).groups(); return int(h) * 3600 + int(m) * 60 + float(s)
t0 = min(sec(e["values"]["startTime"]) for e in ev)
win, site, typ = collections.Counter(), collections.Counter(), collections.Counter()
for e in ev:
    if e["type"] != "jdk.ObjectAllocationSample": continue
    v = e["values"]; t = (sec(v["startTime"]) - t0) * 1000; w = v["weight"] / 2**20
    win[int(t // 500) * 500] += w
    if t < start: continue
    fr = v["stackTrace"]["frames"] if v.get("stackTrace") else []
    ours = [f for f in fr if "coeusyk" in f["method"]["type"]["name"]]
    key = " < ".join(f"{f['method']['name']}:{f.get('lineNumber')}[{f['type'][:3]}]" for f in ours[:4]) or "(no engine frame)"
    site[key] += w; typ[v["objectClass"]["name"].split(".")[-1]] += w
print(label, "MiB per 500 ms:", {k: round(x) for k, x in sorted(win.items())})
if start:
    print("  after", start, "ms:", round(sum(site.values())), "MiB")
    for k, x in site.most_common(6): print(f"   {x:7.0f} {k}")
    print("   classes", {k: round(x) for k, x in typ.most_common(5)})
