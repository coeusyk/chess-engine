"""Recounts the run from the moves of its games with python-chess and the tablebase. It does not use four_men.py or the recorded results.

    python -I recount.py POSITIONS.tsv GAMES.jsonl[.gz] SYZYGY_DIR RESULTS.tsv
"""
import collections
import gzip
import json
import math
import sys

import chess
import chess.syzygy

ARMS = ("classical", "h512_s8_a", "empyrean-1")
table, games, tables, out = sys.argv[1:]
tables = chess.syzygy.open_tablebase(tables)
rows = {line.split("\t")[0]: line.split("\t") for line in open(table, encoding="utf-8").read().splitlines()[1:]}
ok, why, own, short = {}, {}, collections.Counter(), 0


def resistance(board, move):
    """How good a move is for the lost side: a draw is best, then the largest clock plus distance, mate is worst."""
    board.push(move)
    try:
        if board.is_checkmate():
            return -1
        if board.is_stalemate() or board.is_insufficient_material() or tables.probe_wdl(board) != 2:
            return 1000
        total = board.halfmove_clock + tables.probe_dtz(board)
        return total if total <= 100 else 1000
    finally:
        board.pop()


for game in map(json.loads, (gzip.open if games.endswith(".gz") else open)(games, "rt", encoding="utf-8")):
    key = game["id"], game["arm"]
    assert key not in ok, "a game twice"
    _, _, goal, _, fen = rows[game["id"]]
    board = chess.Board(fen)
    hero = board.turn
    assert [s["move"] for s in game["searches"]] == game["moves"][::2]
    own[game["arm"]] += len(game["searches"])
    for uci in game["moves"]:
        move = chess.Move.from_uci(uci)
        assert move in board.legal_moves
        if board.turn != hero and goal == "win":
            short += resistance(board, move) < max(resistance(board, m) for m in board.legal_moves)
        board.push(move)
    rule = "threefold repetition" if board.is_repetition(3) else "fifty-move rule" if board.halfmove_clock >= 100 else "no mate possible" if board.is_insufficient_material() else "stalemate" if board.is_stalemate() else ""
    if goal == "win":
        ok[key] = board.is_checkmate() and board.turn != hero
        if not ok[key]:
            why[key] = rule or ("given away, tablebase draw" if tables.probe_wdl(board) == 0 else "win no longer possible inside the fifty-move rule")
    else:
        ok[key] = bool(rule)
        if not ok[key]:
            why[key] = "draw lost"
assert len(ok) == 600
won, drawn = ([i for i, r in rows.items() if r[2] == g] for g in ("win", "draw"))
print("600 games, each once. Own moves:", dict(own), "| defence moves in won positions that were not the longest:", short)
print("won of 150:", {a: sum(ok[i, a] for i in won) for a in ARMS}, "| held of 50:", {a: sum(ok[i, a] for i in drawn) for a in ARMS})
for name in dict.fromkeys(sorted(r[1] for r in rows.values())):
    print("  ", name, {a: sum(ok[i, a] for i in rows if rows[i][1] == name) for a in ARMS})
for a, b in (ARMS[:2], ARMS[::2]):
    p, q = (sum(ok[i, x] and not ok[i, y] for i in won) for x, y in ((a, b), (b, a)))
    print(f"{a} against {b}: only the first {p}, only the second {q}, one-sided p {sum(math.comb(p + q, k) for k in range(p, p + q + 1)) / 2 ** (p + q):.4f}")
for (arm, name, reason), n in sorted(collections.Counter((a, rows[i][1], w) for (i, a), w in why.items()).items()):
    print("  ", arm, name, reason, n)
with open(out, "w", encoding="utf-8") as f:
    f.write("id\tclass\tgoal\tdtz\t" + "\t".join(ARMS) + "\n")
    for i, r in sorted(rows.items()):
        f.write("\t".join(r[:4]) + "\t" + "\t".join("yes" if ok[i, a] else why[i, a] for a in ARMS) + "\n")
