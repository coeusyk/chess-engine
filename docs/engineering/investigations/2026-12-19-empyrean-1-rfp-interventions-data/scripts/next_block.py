"""Name the next decision that blocks a mate in an intervention run (slice B1, round 2 rule).

Usage: python next_block.py TRACE_ERR FEN MATE_MOVES ATTRIBUTE_DIR [LAST_ITERS]
Reads the trace of the mating root move's subtree and lists, per iteration, the on-track nodes (the mate still holds
from them, by the exact check of the short-mates investigation) that were left without a search: reverse futility,
null move cut, razoring, a transposition table cut or a horizon return. The decision named is the one closest to the
root (smallest ply) in the last traced iteration that has any, ties by order of appearance. Only reverse futility
and null move decisions can be switched off by the diagnostic build; for any other kind the report says so.
"""
import re
import sys
from collections import defaultdict

sys.path.insert(0, sys.argv[4])
from attribute import make_on_track  # noqa: E402

trace, fen, mate_moves = sys.argv[1], sys.argv[2], int(sys.argv[3])
LINE = re.compile(r"^T it=(\d+) pass=(\d+) ply=(\d+) path=(\S*) (.*)$")
KV = re.compile(r"(\w+)=(-?\w+)")
on_track = make_on_track(fen, mate_moves)
EXITS = ("RFP", "NULLCUT", "RAZOR", "TT", "HORIZON")
found = defaultdict(list)
for line in open(trace):
    m = LINE.match(line.rstrip("\n"))
    if not m:
        continue
    it, ps, ply, path, rest = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4), m.group(5)
    kv = dict(KV.findall(rest))
    ex = kv.get("exit")
    if ex not in EXITS or "null" in path.split("-"):
        continue
    if on_track(tuple(filter(None, path.split("-")))):
        found[it].append((ply, ps, path, ex, kv.get("h"), kv.get("score", kv.get("null", kv.get("q"))), kv.get("d"),
                          kv.get("a"), kv.get("b")))
for it in sorted(found):
    print(f"iteration {it}: {len(found[it])} on-track nodes left without a search; closest to the root first")
    for ply, ps, path, ex, h, sc, d, a, b in sorted(found[it], key=lambda x: (x[0], x[1]))[:8]:
        print(f"  ply {ply} pass {ps} path {path} exit {ex} hash {h} depth {d} window {a},{b} score {sc}")
