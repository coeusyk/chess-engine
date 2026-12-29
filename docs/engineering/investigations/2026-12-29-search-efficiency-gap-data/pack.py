"""Writes raw.tar.xz: positions, runs and judgements with only the fields the analysis reads. python -I pack.py OUT.tar.xz

Growth rows keep id, depth, moves and ns, and all counters in the last row up to 1,000,000 moves. The growth of the knocked out
searches keeps id, depth and moves, budget rows id, budget and move, judgements id, move, e and the judge's score.
"""
import io
import json
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def growth(rows):
    last = {}
    for n, r in enumerate(rows):
        if r["moves"] <= 1e6:
            last[r["id"]] = n
    keep = set(last.values())
    return [r if n in keep else {k: r[k] for k in ("id", "depth", "moves", "ns")} for n, r in enumerate(rows)]


def pick(*keys):
    return lambda rows: [{k: r[k] for k in keys} for r in rows]


KINDS = {"growth": growth, "kgrowth": pick("id", "depth", "moves"), "judge": pick("id", "move", "e", "cp"), "static": pick("id", "value")}
STATIC = ("sf19/st-own.jsonl", "sf19/st-emp.jsonl", "vex/st-cla.jsonl", "c22k/st-own.jsonl")
files = [*HERE.glob("runs/*/*.jsonl"), *HERE.glob("judge/*.jsonl"), *HERE.glob("corpus/*.tsv"), *(HERE / f for f in STATIC)]
with tarfile.open(sys.argv[1], "w:xz", preset=9) as tar:
    for f in sorted(files):
        name = f.relative_to(HERE)
        if f.suffix == ".tsv":
            data = f.read_bytes()
        else:
            kind = {"runs": name.parts[1], "judge": "judge"}.get(name.parts[0], "static")
            rows = KINDS.get(kind, pick("id", "budget", "move"))([json.loads(l) for l in f.open()])
            data = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode()
        info = tarfile.TarInfo(name.as_posix())
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
