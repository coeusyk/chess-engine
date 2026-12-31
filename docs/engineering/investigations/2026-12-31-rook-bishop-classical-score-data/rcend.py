"""rcend.py EVALUATOR(classical|network) LABEL=DIR ... : the registered endgames of several builds side by side, judged against v0.9.0 by the registered judge."""
import json
import os
import subprocess
import sys

R = os.environ["RUN"] + "/results/endgames/"
JUDGE = "../../chess-engine-wt-release/docs/engineering/investigations/2026-12-30-release-0100-qualification-data/release_checks.py"
load = lambda d: {r["id"]: r for r in map(json.loads, open(d + "/results.jsonl"))}  # noqa: E731
ev = sys.argv[1]
builds = {"v0.9.0": R + "old-" + ev, "candidate": R + "new-" + ev, **dict(a.split("=") for a in sys.argv[2:])}
data = {k: load(d) for k, d in builds.items()}
for k, d in builds.items():
    done = [(r["goal"], (r.get("game") or {}).get("result")) for r in data[k].values()]
    p = subprocess.run([sys.executable, JUDGE, "endgames", builds["v0.9.0"], d], capture_output=True, text=True)
    v = json.loads(p.stdout[p.stdout.index("{"):p.stdout.rindex("}") + 1])
    print(f"{k:10} wins {sum(x == ('win', 'completed win') for x in done)} of {sum(g == 'win' for g, _ in done)}, draws {sum(x == ('draw', 'completed draw') for x in done)} of {sum(g == 'draw' for g, _ in done)}, "
          f"registered judge: pass {v['pass']} exit {p.returncode}", {a: b for a, b in v.items() if a not in ("larger_positions", "pass", "same_positions", "open", "not_measured") and b})
for i in data["v0.9.0"]:
    res = [(r[i].get("game") or {}).get("result") for r in data.values()]
    first = [(r[i].get("first_move") or {}) for r in data.values()]
    if len(set(res)) > 1:
        print(i, dict(zip(data, res)))
