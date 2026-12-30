"""Teacher forced replay: walk the recorded games of the candidate (seed 1 starts) with a variant engine. The variant sees
the same positions in the same order and keeps its own tables, but the game continues with the recorded moves. So each
searched move is paired, position by position, with the move the candidate played.

    tf.py OUT.jsonl [vex.off list]      DIAG as in dlab.py. Positions 12 plies or less from mate end a game.
    tf.py --report OUT.jsonl ...        paired summary against the recorded moves
"""
import json
import os
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import chess

import lab

local = lab.Local()


def lost(board, uci):
    """Plies further from mate than the best move, for the side to move."""
    before = abs(local.probe(board)[1])
    board.push_uci(uci)
    value = 0 if board.is_checkmate() else abs(local.probe(board)[1]) - (before - 1)
    board.pop()
    return value


def games():
    return [r for r in map(json.loads, open(HERE.parent / "pop.jsonl", encoding="ascii"))
            if r["set"] == "kbbk" and r["jar"] == "new" and r["off"] == os.environ.get("LINES", "")]  # LINES=cont_hist: its games


def run(out, off):
    extra = tuple(f"-Ddiag.{p}" for p in os.environ.get("DIAG", "").split(",") if p)
    for g, row in enumerate(games()):
        board = chess.Board(row["fen"])
        with lab.engine("diag-kbbk", off, False, extra) as vex:
            for k in range(0, len(row["moves"]), 2):
                before = abs(local.probe(board)[1])
                if before <= 12:
                    break
                if os.environ.get("FRESH"):  # no carried table, history or heuristics; the game's moves are still given
                    vex.uci.send("ucinewgame")
                if os.environ.get("TTCLEAR"):  # a resize allocates an empty transposition table; the histories stay
                    vex.uci.send("setoption name Hash value 64")
                s = vex.search(row["fen"], row["moves"][:k], lab.ea.VEX_NODES)
                rec = {"game": g, "ply": k, "dist": before, "move": s["move"], "recorded": row["moves"][k],
                       "lost": lost(board, s["move"]), "lost_recorded": lost(board, row["moves"][k]), "depth": s["depth"]}
                with open(out, "a", encoding="ascii") as f:
                    f.write(json.dumps(rec) + "\n")
                for uci in row["moves"][k:k + 2]:
                    board.push_uci(uci)


def report(paths):
    for path in paths:
        rows = list(map(json.loads, open(path, encoding="ascii")))
        for band, keep in (("all", lambda d: True), ("13-22", lambda d: d <= 22), ("23+", lambda d: d > 22)):
            v = [r for r in rows if keep(r["dist"])]
            n = len(v)
            per_game = {}
            for r in v:
                per_game[r["game"]] = per_game.get(r["game"], 0) + r["lost"] - r["lost_recorded"]
            d, rng = list(per_game.values()), random.Random(1)
            p = (1 + sum(abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= abs(sum(d)) for _ in range(20000))) / 20001
            print(f"{Path(path).stem:14s} {band:5s} n {n:4d} games {len(d):2d} | lost {sum(r['lost'] for r in v) / n:5.3f} recorded {sum(r['lost_recorded'] for r in v) / n:5.3f}"
                  f" | best {100 * sum(r['lost'] <= 0 for r in v) / n:2.0f}% recorded {100 * sum(r['lost_recorded'] <= 0 for r in v) / n:2.0f}%"
                  f" | same move {100 * sum(r['move'] == r['recorded'] for r in v) / n:3.0f}% | p by game {p:.4f}")


if __name__ == "__main__":
    if sys.argv[1] == "--report":
        report(sys.argv[2:])
    else:
        run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
