"""Target sets S and random control sets for slice B1.

Usage: python build_sets.py POSID CLS_TSV TRACE_ERR RFP_DUMP OUTDIR
  POSID     60, 438 or src3
  CLS_TSV   revision 3's classification (one row per reverse futility exit of the traced subtree)
  TRACE_ERR a trace of the same search that prints h= (the engine hash) on each reverse futility exit line
  RFP_DUMP  every reverse futility cut of the whole search: "hash ply depth" per line
Writes OUTDIR/S-POSID.txt (one hexadecimal hash per line, the on-track positions reachable by real moves),
OUTDIR/S-POSID-paths.tsv (path, hash, iterations) and OUTDIR/R-POSID-seedN.txt for seeds 1, 2 and 3: random sets of
the size of S drawn from the whole search's reverse futility exits that are not in S and not on the track.
"""
import csv
import random
import re
import sys
from pathlib import Path

posid, cls, trace, dump, out = sys.argv[1:6]
out = Path(out)
LINE = re.compile(r"^T it=(\d+) pass=(\d+) ply=(\d+) path=(\S*) .* h=([0-9a-f]+) exit=RFP ")
hash_of = {}
for line in open(trace):
    m = LINE.match(line)
    if m:
        it, ps, ply, path, h = m.groups()
        hash_of[(int(it), int(ps), path)] = h

rows = list(csv.DictReader(open(cls), delimiter="\t"))
on_track, off_track_rows = {}, set()
for r in rows:
    key = (int(r["it"]), int(r["pass"]), r["path"])
    h = hash_of[key]
    if r["sf_mate"] == "1":
        if "null" in r["path"].split("-"):
            continue  # not a position of a real game: reached through a null move
        on_track.setdefault(h, {"path": r["path"], "its": set()})["its"].add(int(r["it"]))
    else:
        off_track_rows.add(h)
S = sorted(on_track)
(out / f"S-{posid}.txt").write_text("".join(h + "\n" for h in S))
with open(out / f"S-{posid}-paths.tsv", "w") as f:
    for h in S:
        f.write(f"{on_track[h]['path']}\t{h}\t{','.join(map(str, sorted(on_track[h]['its'])))}\n")
skipped_null = sorted({r["path"] for r in rows if r["sf_mate"] == "1" and "null" in r["path"].split("-")})

pool = set()
for line in open(dump):
    pool.add(line.split()[0])
pool -= set(S)
for r in rows:  # every exit that revision 3 classed as on the track stays out of the pool, null paths included
    if r["sf_mate"] == "1":
        pool.discard(hash_of[(int(r["it"]), int(r["pass"]), r["path"])])
pool = sorted(pool)
for seed in (1, 2, 3):
    pick = random.Random(seed).sample(pool, len(S))
    (out / f"R-{posid}-seed{seed}.txt").write_text("".join(h + "\n" for h in pick))
print(posid, "S", len(S), "positions", [on_track[h]["path"] for h in S], "null-path rows left out", skipped_null,
      "pool", len(pool))
