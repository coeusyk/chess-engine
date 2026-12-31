"""threads_games.py JAR THREADS NET SET SEED N LEAST OUT : games of lab.many with several search threads. A crash or an illegal move raises, a lost win is counted."""
import json
import sys

import chess

import lab
import rook

jar, threads, net, name, seed, n, least, out = sys.argv[1:]
lab.ea.VEX_OPTIONS["Threads"] = int(threads)
local, rows = lab.Local(), []
for fen in lab.positions(name, int(n), int(seed), int(least)):
    with rook.engine(jar, net) as vex:
        r = lab.outcome({"fen": fen}, vex, local)
    b = chess.Board(fen)
    for m in r["moves"]:
        assert chess.Move.from_uci(m) in b.legal_moves, (fen, m)
        b.push_uci(m)
    rows.append({"fen": fen, **r})
open(out, "w").write("".join(json.dumps(r) + "\n" for r in rows))
won = [r["plies"] for r in rows if r["result"] == "completed win"]
print(jar, threads, "threads", name, "won", len(won), "of", len(rows), "mean plies", round(sum(won) / max(1, len(won)), 1), "longest", max(won, default=0))
