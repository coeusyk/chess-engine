#!/usr/bin/env bash
# The port check: the branch build without the bound gives develop's lines, each arm's depth-8 counts, and the
# number of positions on which each arm gives develop's lines.
set -euo pipefail
NET=networks/empyrean-1/empyrean-1.nnue
V="java --add-modules jdk.incubator.vector"
mkdir -p ../lc lab-out/sig
javac -cp lab-jars/cand.jar -d ../lc lab/LabCounts.java
for a in base cand 493 494 490 593 587 hist; do
  echo "$a $($V -cp ../lc:lab-jars/$a.jar LabCounts)"
done
echo "cand+bound $($V -Dlab.mdp=true -cp ../lc:lab-jars/cand.jar LabCounts)"
echo "razor $($V -Dvex.off=razoring -cp ../lc:lab-jars/cand.jar LabCounts)"
for ev in classical "$NET"; do
  n=nnue; if [ "$ev" = classical ]; then n=classical; fi
  for s in bench31:13 middle40:12; do
    for v in base cand bound 493 494 490 593 587 hist; do
      jar=$v; jvm=""
      if [ "$v" = bound ]; then jar=cand; jvm="-Dlab.mdp=true"; fi
      # No trailing blank: xargs -L would join the line with the next one.
      echo "lab-jars/$jar.jar $ev lab/${s%:*}.fens ${s#*:} lab-out/sig/$n-${s%:*}-$v.json${jvm:+ $jvm}"
    done
  done
done | xargs -P 4 -L 1 sh -c 'python3 lab/sig.py "$@"' _ > /dev/null
python3 - <<'PY'
import json
for ev in ("classical", "nnue"):
    for s in ("bench31", "middle40"):
        base = json.load(open(f"lab-out/sig/{ev}-{s}-base.json"))
        for v in ("cand", "bound", "493", "494", "490", "593", "587", "hist"):
            rows = json.load(open(f"lab-out/sig/{ev}-{s}-{v}.json"))
            same = sum(a["lines"] == b["lines"] for a, b in zip(rows, base))
            print(f"SIG {ev} {s} {v}: identical to develop on {same} of {len(base)}, nodes {sum(r['nodes'] for r in rows)} "
                  f"against {sum(r['nodes'] for r in base)}")
PY
