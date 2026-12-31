"""causal_whole.py IN OUT : added after the first in-tree test had failed. The same positions and real state, but the rule acts in the whole
tree of the one search. Arms: no score of a deeper old entry, and as the matched control no score of an old entry of exactly the depth asked for.
The positions were chosen by the recorded move and the emptied table, so neither arm had a part in the choice."""
import json
import sys

import chess

import lab

games = [r for r in map(json.loads, open("pop.jsonl")) if r["set"] == "kbbk" and r["jar"] == "new" and r["off"] == ""]
local = lab.Local()


def left(board, uci):
    board.push_uci(uci)
    c, d = ("loss", 0) if board.is_checkmate() else local.probe(board)
    board.pop()
    return abs(d) if c == "loss" else 999


for r in [r for r in map(json.loads, open(sys.argv[1])) if "better" in r]:
    g, ply, board = games[r["game"]], r["ply"], chess.Board(r["fen"])
    row = {k: r[k] for k in ("fen", "game", "ply", "recorded", "recorded_left", "clear", "clear_left")}
    for arm in ("deeper", "shallow"):
        with lab.engine("tt", "", False, (f"-Ddiag.old={arm}", f"-Ddiag.at={ply // 2 + 2}")) as vex:
            for k in range(0, ply + 1, 2):
                s = vex.search(g["fen"], g["moves"][:k], lab.ea.VEX_NODES)
                assert k == ply or s["move"] == g["moves"][k]
        row[arm], row[arm + "_left"] = s["move"], left(board, s["move"])
    with open(sys.argv[2], "a") as f:
        f.write(json.dumps(row) + "\n")
