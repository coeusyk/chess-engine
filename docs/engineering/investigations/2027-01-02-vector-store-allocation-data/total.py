"""Running total of failed class checks that C2 adds up over the inlined methods of applyFusedMoveDelta, and the class checks it emitted as traps or as virtual calls.
python3 -I total.py EXPERIMENT"""
import importlib.util, json, re, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("a", "analyze.py"); a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)
rows = [json.loads(l) for l in open(f"{sys.argv[1]}/runs.jsonl")]
for r in sorted(rows, key=lambda r: (r["arm"], r["peak"])):
    label = f"{r['arm'].replace(' ', '_')}-r{r['round']}"; f = Path(f"jit/{label}.jit")
    if not f.exists(): continue
    cur, out = None, []
    for l in open(f, errors="replace"):
        if l.startswith("<task "):
            cur = l if not re.search(r" level='\d'", l) and " applyFusedMoveDelta " in l else None; total = virt = stores = 0; at = None
        elif cur and l.startswith("<task_done"):
            out.append((float(re.search(r"stamp='([\d.]+)'", cur)[1]), total, virt, stores)); cur = None
        elif cur:
            if m := re.search(r"<observe trap='class_check' count='\d+' total='(\d+)'", l): total = int(m[1])
            elif "<virtual_call" in l: virt += 1
            elif "<intrinsic id='_VectorStoreOp'" in l: stores += 1
    g = a.log(Path(f"gc/{label}.log"))["garbage"]
    print(f"{label:28} peak {r['peak']:5.0f} garbage {g:5} :: " + "  ".join(f"[{t:.3f}s total {x}, virtual calls {v}, stores {s}]" for t, x, v, s in sorted(out)))
