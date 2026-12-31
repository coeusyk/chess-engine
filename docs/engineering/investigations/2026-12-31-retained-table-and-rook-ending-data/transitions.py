"""transitions.py : games from KBB v KP starts. Searches before and from the first bare-king root, fix against candidate and v0.9.0."""
import json
import statistics

import chess

L = lambda label: {r["fen"]: r for r in map(json.loads, open(f"tt/kbbkp-1/{label}.jsonl"))}
new, fix, old = L("new"), L("fix"), L("old")
before = equal = reached = after = 0
for fen, f in fix.items():
    board, n, first = chess.Board(fen), new[fen], None
    for i in range(len(f["depths"])):
        if first is None and not board.pawns and chess.popcount(board.occupied_co[False]) == 1:
            first = i
        if first is None:
            before += 1
            equal += all(f[k][j] == n[k][j] for k, j in (("moves", 2 * i), ("scores", i), ("depths", i)))
        for uci in f["moves"][2 * i:2 * i + 2]:
            board.push_uci(uci)
    if first is not None:
        reached += 1
        after += len(f["depths"]) - first
print(f"starts {len(fix)}, searches before the bare-king root {before}, equal to the candidate {equal}; games that reach it {reached}, searches from there on {after}")
for name, g in (("v0.9.0", old), ("candidate", new), ("fix", fix)):
    won = [r["plies"] for r in g.values() if r["result"] == "completed win"]
    print(f"{name:10s} won {len(won)} of {len(g)}, plies {statistics.mean(won):.1f}, longest {max(won)}")
d = [fix[f]["plies"] - new[f]["plies"] for f in fix if fix[f]["result"] == new[f]["result"] == "completed win"]
print(f"fix minus candidate {statistics.mean(d):+.2f} plies, 95% interval half width {1.96 * statistics.stdev(d) / len(d) ** .5:.2f}, n {len(d)}")
