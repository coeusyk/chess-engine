"""Exact classification of sampled late-quiet skips (lines 'S fen|move|static|alpha|left'). No engine is run.

    d2-skips.py LOG
"""
import collections
import sys

import chess

import lab

RANK = {"loss": 2, "blessed-loss": 1, "draw": 0, "cursed-win": -1, "win": -2}  # child category, higher is better for the mover


def main():
    local, seen, t = lab.Local(), {}, collections.Counter()
    for line in open(sys.argv[1], encoding="ascii"):
        if not line.startswith("S "):
            continue
        fen, move, _, _, left = line[2:].strip().split("|")
        if fen not in seen:
            seen[fen] = {m["uci"]: RANK[m["category"]] for m in local.get(fen)["moves"]}
        moves = seen[fen]
        best = max(moves.values())
        board = chess.Board(fen)
        us = board.occupied_co[board.turn]
        side = "R+B side" if chess.popcount(us) == 3 else "lone R side" if chess.popcount(us) == 2 else "other"
        zero = "no depth left" if left == "0" else "depth left"
        for key in ((side, zero), ("all", "all")):
            t[key, "n"] += 1
            if best == -2:
                t[key, "lost anyway"] += 1
                continue
            keepers = [m for m, v in moves.items() if v == best]
            t[key, "only keeper skipped"] += keepers == [move]
            t[key, "some keeper skipped"] += moves[move] == best
            t[key, "position has one keeper"] += len(keepers) == 1
    for key in sorted({k for k, _ in t}):
        n = t[key, "n"]
        print(f"{key[0]:12s} {key[1]:14s} skips {n:6d}  lost anyway {t[key, 'lost anyway']:5d}  skipped move keeps the result {t[key, 'some keeper skipped']:5d}"
              f"  positions with one keeper {t[key, 'position has one keeper']:5d}  of those the keeper was skipped {t[key, 'only keeper skipped']:4d}")


if __name__ == "__main__":
    main()
