#!/usr/bin/env bash
# One shard ($SHARD, a name from lab/shards.json). Round 4 of the study: the mate results of rounds 2 and 3 on 500
# held out positions (rows 1,000 to 1,499 of the mate file, from the razoring ablation record of 2026-12-19), Classical.
# Rounds 1 to 3 are this file at the three commits before.
set -euo pipefail
export JAVA="java --add-modules jdk.incubator.vector -Xmx2g -Dvex.nodeAccounting=true"
export LAB="-cp lab-jars/cand.jar"
export MAIN=coeusyk.game.chess.core.search.LabMain
mkdir -p lab-out/t

python3 - <<'PY'
import json, zipfile
z = zipfile.ZipFile("docs/engineering/investigations/2026-12-19-empyrean-1-razoring-ablation-data/results.zip")
rows = [json.loads(l) for l in z.read("rows-disjoint.jsonl").decode().splitlines() if l.strip()]
used = {l.split("\t")[0] for l in open("lab/mates.tsv").read().splitlines() if l.strip()}
assert len(rows) == 500 and not [r for r in rows if r["fen"] in used]
open("lab-out/heldout.tsv", "w").write("".join(f'{r["fen"]}\t{r["mate"]}\t{r["id"]}\n' for r in rows))
print("held out positions", len(rows))
PY

mate_job() {
  read -r name args <<< "$1"
  for calls in 30000 240000; do
    $JAVA $args $LAB $MAIN mates classical lab-out/heldout.tsv "$calls" "lab-out/t/classical-$name-$calls.tsv"
    awk -F'\t' -v n="classical $name $calls" '{w+=$3} END {printf "%s: solved within length %d of %d\n", n, w, NR}' "lab-out/t/classical-$name-$calls.tsv"
  done
}
export -f mate_job

JOBS=("base" "off-razoring -Dvex.off=razoring" "off-static4 -Dvex.off=rfp,razoring,futility,nmp" "off-lmr -Dvex.off=lmr"
  "n16s1 -Dlab.noise=16 -Dlab.seed=1" "n16s2 -Dlab.noise=16 -Dlab.seed=2" "n16s3 -Dlab.noise=16 -Dlab.seed=3"
  "pst -Dlab.eval=pst")
printf '%s\n' "${JOBS[@]}" | xargs -P 4 -d '\n' -I{} bash -c 'set -euo pipefail; mate_job "$0"' {}

python3 - <<'PY'
import glob, os
from math import comb
data = {}
for p in glob.glob("lab-out/t/*.tsv"):
    name, calls = os.path.basename(p)[len("classical-"):-4].rsplit("-", 1)
    data[(name, int(calls))] = [int(l.split("\t")[2]) for l in open(p)]
for calls in (30000, 240000):
    base = data[("base", calls)]
    for (name, c), v in sorted(data.items()):
        if c != calls or name == "base":
            continue
        g = sum(1 for a, b in zip(base, v) if b and not a)
        l = sum(1 for a, b in zip(base, v) if a and not b)
        n = g + l
        p = 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(min(g, l) + 1)) / 2 ** n)
        print(f"HELDOUT {calls} {name}: {sum(v)} against base {sum(base)}, gained {g} lost {l}, two sided sign p {p:.2g}")
PY
