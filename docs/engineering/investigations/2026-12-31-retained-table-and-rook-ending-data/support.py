"""Task 6: is the played move held up by deeper old scores below it?

    support.py OUT RULE N     RULE is the diag.old list that is under suspicion (nocut, deeper, ...)

Second prediction of task 6. Positions: games of the candidate (seed 2) where its move loses at least 2 plies and the emptied table does better. The game is repeated in a fresh engine up to that search, so the table and the histories are the real ones. Only the
search in question is changed. Arms:
    clear     (every earlier search has to repeat the recorded move) the table is emptied for this search. The position counts only when that gives a better move, B
    control   RULE below another move only: the one whose exact distance is nearest to that of B, the recorded move excepted
    chosen    RULE below the recorded move only
"""
import json
import random
import sys

import chess

import lab

out, rule, limit = sys.argv[1], sys.argv[2], int(sys.argv[3])
local = lab.Local()
games = [r for r in map(json.loads, open("pop-kbbk2.jsonl")) if r["jar"] == "new" and r["off"] == ""]  # seed 2, never used for a mechanism
rows = []  # every move that loses at least 2 plies at a distance above 12, in random order. An emptied table was not tried on them before
for g, r in enumerate(games):
    d = [abs(x) for x in r["dtz"]]
    rows += [{"game": g, "ply": 2 * i} for i in range(len(d) - 1) if d[i] > 12 and d[i + 1] - (d[i] - 2) >= 2]
random.Random(6).shuffle(rows)


def after(board, uci):
    """Exact distance to mate that remains after a move, large when it gives the win away."""
    board.push_uci(uci)
    if board.is_checkmate():
        d = 0
    else:
        c, d = local.probe(board)
        d = abs(d) if c == "loss" else 999
    board.pop()
    return d


def choice(g, ply, *flags):
    with lab.engine("tt", "", False, flags) as vex:
        for k in range(0, ply + 1, 2):
            s = vex.search(g["fen"], g["moves"][:k], lab.ea.VEX_NODES)
            if k < ply:
                assert s["move"] == g["moves"][k], (g["fen"], k)
    return s["move"]


done = 0
for r in rows:
    if done == limit:
        break
    g, ply = games[r["game"]], r["ply"]
    board = chess.Board(g["fen"])
    for m in g["moves"][:ply]:
        board.push_uci(m)
    n, bad = ply // 2 + 2, g["moves"][ply]  # the warm-up search at start is number 1
    dist = {m.uci(): after(board, m.uci()) for m in board.legal_moves}
    best = choice(g, ply, "-Ddiag.old=clear", f"-Ddiag.at={n}")
    row = {"fen": board.fen(), "game": r["game"], "ply": ply, "recorded": bad, "recorded_left": dist[bad], "clear": best, "clear_left": dist[best]}
    if dist[best] < dist[bad]:
        other = min((m for m in dist if m not in (best, bad)), key=lambda m: (abs(dist[m] - dist[best]), m))
        row.update(other=other, other_left=dist[other])
        for arm, move in (("control", other), ("chosen", bad)):
            row[arm] = choice(g, ply, f"-Ddiag.old={rule}", f"-Ddiag.at={n}", f"-Ddiag.only={move}")
            row[arm + "_left"] = dist[row[arm]]
        done += 1
    with open(out, "a") as f:
        f.write(json.dumps(row) + "\n")
