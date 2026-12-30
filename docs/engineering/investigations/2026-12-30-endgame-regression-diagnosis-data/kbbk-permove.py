"""Per White move statistics of population games: plies lost against the exact distance, from local tables.

    permove.py FILE.jsonl [FILE.jsonl ...]

Rows with set kbbk only. near: distance before the move at most 12 plies; mid: 13 to 22; far: 23 and more.
"""
import collections
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chess

import lab

local, memo = lab.Local(), {}


def dist(board):
    """Distance for the winning side: plies to zeroing, None when the win is gone."""
    key = board.fen().rsplit(" ", 2)[0]
    if key not in memo:
        cat, dtz = local.probe(board)
        memo[key] = abs(dtz) if cat in ("win", "loss") else None
    return memo[key]


groups = collections.defaultdict(list)
for path in sys.argv[1:]:
    for r in map(json.loads, open(path, encoding="ascii")):
        if r["set"] == "kbbk":
            groups[r["jar"] + ("-" + r["off"] if r["off"] else "") + " " + Path(path).stem].append(r)

for name, games in sorted(groups.items()):
    stat = collections.defaultdict(list)
    for g in games:
        board = chess.Board(g["fen"])
        for k, uci in enumerate(g["moves"]):
            white = k % 2 == 0
            if white:
                before = dist(board)
            board.push_uci(uci)
            if white and before is not None:
                after = dist(board)
                if after is None:
                    continue
                lost = after - (before - 1) if not board.is_checkmate() else 0
                band = "near" if before <= 12 else "mid" if before <= 22 else "far"
                stat[band].append(lost)
                stat["all"].append(lost)
    plies = [g["plies"] for g in games]
    out = [f"{name:36s} games {len(games):3d} mean plies {sum(plies) / len(plies):5.1f}"]
    for band in ("all", "far", "mid", "near"):
        v = stat[band]
        if v:
            out.append(f"{band} n {len(v):4d} lost {sum(v) / len(v):4.2f} best {100 * sum(x <= 0 for x in v) / len(v):2.0f}% back {100 * sum(x > 1 for x in v) / len(v):2.0f}%")
    print(" | ".join(out))
