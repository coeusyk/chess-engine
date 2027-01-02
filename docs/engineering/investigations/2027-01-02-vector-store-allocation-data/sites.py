"""Every call in C2 compilations of applyFusedMoveDelta whose profile has one receiver class: the running total of failed class checks when C2 reached it, and what it
emitted for another class, a trap (the class stays known) or a virtual call (it is lost).  python3 -I sites.py EXPERIMENT..."""
import collections, json, re, sys
out = collections.Counter(); low, high = [], []
for e in sys.argv[1:]:
    for r in map(json.loads, open(f"{e}/runs.jsonl")):
        if "limit" in r["arm"]: continue
        cur = None
        for l in open(f"jit/{r['arm'].replace(' ', '_')}-r{r['round']}.jit", errors="replace"):
            if l.startswith("<task "): cur = l if not re.search(r" level='\d'", l) and " applyFusedMoveDelta " in l else None; total, site = 0, None
            elif not cur: continue
            elif l.startswith("<task_done"): cur = None
            elif m := re.search(r"<observe trap='class_check' count='[1-9]\d*' total='(\d+)'", l): total = int(m[1])
            elif "<call " in l and "virtual='1'" in l and "receiver=" in l and "receiver2=" not in l: site = total
            elif site is not None and "<uncommon_trap" in l and "monomorphic vcall checkcast" in l: out["trap", site >= 100] += 1; low.append(site); site = None
            elif site is not None and "<virtual_call" in l: out["virtual call", site >= 100] += 1; high.append(site); site = None
            elif "<parse " in l: site = None
print(f"total below 100: {out['trap', False]} traps, {out['virtual call', False]} virtual calls\ntotal 100 or more: {out['trap', True]} traps, {out['virtual call', True]} virtual calls")
print("highest total with a trap", max(low), "| lowest total with a virtual call", min(high))
