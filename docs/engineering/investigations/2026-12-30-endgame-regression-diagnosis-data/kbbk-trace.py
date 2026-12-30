"""In tree samples from the diagnostic jar: where the tablebase's best move stands in the move order with continuation
history (searched) and without it (the same node, the same tables). Index 0 is searched first; from index 4 a quiet move
is reducible. R is the reduction of an improving node from the engine's formula, 0 below index 4.

    trace.py trace.txt
"""
import collections
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chess

import lab

local, memo = lab.Local(), {}


def value(board):
    """For the side that just moved: (rank of outcome, distance). Higher is better for that side."""
    key = board.fen().rsplit(" ", 2)[0]
    if key not in memo:
        if board.is_checkmate():
            memo[key] = (2, 0)
        else:
            cat, dtz = local.probe(board)
            memo[key] = ({"loss": 2, "draw": 1, "cursed-win": 1, "blessed-loss": 1, "win": 0}[cat], abs(dtz or 0))
    return memo[key]


def best_index(board, moves):
    """Index in 'moves' of the first tablebase best move, and how many moves are best."""
    values = []
    for token in moves:
        f, t = map(int, token.split("-"))
        move = chess.Move(chess.square(f % 8, 7 - f // 8), chess.square(t % 8, 7 - t // 8))
        board.push(move)
        rank, d = value(board)
        board.pop()
        # winner: the shortest win; loser: the draw, else the longest resistance
        values.append((rank, -d if rank == 2 else d))
    top = max(values)
    return values.index(top), values.count(top)


def reduction(depth, index):
    return 0 if index < 4 or depth < 3 else max(1, int(1 + math.log(depth) * math.log(index + 1) / 1.7))


rows, tables = collections.defaultdict(list), []
for line in open(sys.argv[1], encoding="ascii"):
    if line.startswith("T "):
        tables.append(tuple(map(int, line.split()[2::2])))
        continue
    _, fen, ply, depth, pv, cont, base = line.rstrip("\n").split(";")
    board = chess.Board(fen)
    if len(board.piece_map()) != 4 or board.is_game_over() or local.probe(board)[0] not in ("win", "loss"):
        continue
    cont, base = cont.split(), base.split()
    i, n = best_index(board, cont)
    j, _ = best_index(board, base)
    if n == len(cont):
        continue
    side = "winner" if board.turn == chess.WHITE else "loser"
    rows[side, "all"].append((i, j, int(depth), len(cont), n))
    rows[side, "pv" if pv == "1" else "non-pv"].append((i, j, int(depth), len(cont), n))
    rows[side, "depth 6+" if int(depth) >= 6 else "depth 3-5"].append((i, j, int(depth), len(cont), n))
    d = abs(local.probe(board)[1])
    rows[side, "dist 1-12" if d <= 12 else "dist 13-22" if d <= 22 else "dist 23+"].append((i, j, int(depth), len(cont), n))

for key, v in sorted(rows.items()):
    m = len(v)
    print(f"{key[0]:7s} {key[1]:10s} n {m:6d} moves {sum(r[3] for r in v) / m:4.1f} | best move index with/without cont "
          f"{sum(r[0] for r in v) / m:5.2f} / {sum(r[1] for r in v) / m:5.2f} | index >= 4 {100 * sum(r[0] >= 4 for r in v) / m:3.0f}% / {100 * sum(r[1] >= 4 for r in v) / m:3.0f}%"
          f" | mean R {sum(reduction(r[2], r[0]) for r in v) / m:4.2f} / {sum(reduction(r[2], r[1]) for r in v) / m:4.2f}"
          f" | index 0 {100 * sum(r[0] == 0 for r in v) / m:3.0f}% / {100 * sum(r[1] == 0 for r in v) / m:3.0f}%")
if tables:
    tail = [t for t in tables if t[0]]
    print(f"table at the start of a search: {len(tables)} searches, used entries mean {sum(t[0] for t in tail) / max(1, len(tail)):.0f}"
          f" max {max(t[0] for t in tables)}, at +3/4 of the limit mean {sum(t[1] for t in tail) / max(1, len(tail)):.0f} max {max(t[1] for t in tables)},"
          f" at -3/4 mean {sum(t[2] for t in tail) / max(1, len(tail)):.0f} max {max(t[2] for t in tables)}")
