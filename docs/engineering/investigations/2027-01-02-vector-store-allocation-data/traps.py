"""Executed deoptimisations by a failed class check in the JDK's vector classes, per run, against the run's garbage.  python3 -I traps.py EXPERIMENT [REASONS]"""
import collections, importlib.util, json, re, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("a", "analyze.py"); a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)
rows = [json.loads(l) for l in open(f"{sys.argv[1]}/runs.jsonl")]
for r in sorted(rows, key=lambda r: (r["arm"], r["peak"])):
    label = f"{r['arm'].replace(' ', '_')}-r{r['round']}"
    hits = collections.Counter(); first = {}
    lines = open(f"jit/{label}.jit", errors="replace").read().splitlines()
    for k, l in enumerate(lines):
        if not l.startswith("<uncommon_trap thread="): continue
        reason = re.search(r"reason='([^']+)'", l)[1]
        # the first jvms line is the innermost frame: the method and bytecode at which the compiled code gave up
        j = next((x for x in lines[k + 1:k + 4] if x.startswith("<jvms")), None)
        if not j or "incubator" not in j: continue
        m = re.search(r"bci='(-?\d+)' method='(\S+) (\S+) ", j)
        name = f"{reason} {m[2].split('.')[-1].split('/')[-1]}.{m[3]}@{m[1]}"
        hits[name] += 1; first.setdefault(name, re.search(r"stamp='([\d.]+)'", l)[1])
    print(f"{label} peak {r['peak']:.0f} garbage {a.log(Path(f'gc/{label}.log'))['garbage']} ::", "; ".join(f"{k} x{v} from {first[k]}" for k, v in hits.items()) or "none")
