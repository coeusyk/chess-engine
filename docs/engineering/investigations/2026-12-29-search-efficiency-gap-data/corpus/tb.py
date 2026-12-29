"""600 five piece positions whose result can be thrown away: python -I tb.py SYZYGY_DIR OUTDIR

At least one legal move keeps the win or draw value and at least one gives it away. Halfmove clock 0, WDL with the fifty move rule.
"""
import itertools
import random
import sys
from pathlib import Path

import chess
import chess.syzygy

rng = random.Random(20261229)
tables = chess.syzygy.open_tablebase(sys.argv[1])
out = Path(sys.argv[2])
names = {p.stem for p in Path(sys.argv[1]).glob("*.rtbw")}
PIECES = "QRBNP"
sigs = []
for w in range(1, 4):
    for a in itertools.combinations_with_replacement(PIECES, w):
        for b in itertools.combinations_with_replacement(PIECES, 3 - w):
            if f"K{''.join(a)}vK{''.join(b)}" in names or f"K{''.join(b)}vK{''.join(a)}" in names:
                sigs.append((a, b))
print(len(sigs), "signatures")


def sign(v):
    return (v > 1) - (v < -1)  # cursed wins and blessed losses are draws


rows, moves_rows, used, tries = [], [], {}, 0
while len(rows) < 600:
    tries += 1
    a, b = rng.choice(sigs)
    if used.get((a, b), 0) >= 30:
        continue
    board = chess.Board(None)
    squares = rng.sample(range(64), 5)
    flip = rng.random() < 0.5
    ok = True
    for sq, (p, white) in zip(squares, [("K", True), ("K", False)] + [(p, True) for p in a] + [(p, False) for p in b]):
        if p == "P" and chess.square_rank(sq) in (0, 7):
            ok = False
        board.set_piece_at(sq, chess.Piece.from_symbol(p if white != flip else p.lower()))
    board.turn = rng.random() < 0.5
    if not ok or not board.is_valid() or board.is_game_over():
        continue
    root = sign(tables.probe_wdl(board))
    if root < 0:
        continue
    res = []
    for m in board.legal_moves:
        board.push(m)
        v = 1 if board.is_checkmate() else 0 if board.is_stalemate() or board.is_insufficient_material() else -sign(tables.probe_wdl(board))
        board.pop()
        res.append((m.uci(), v))
    if min(v for _, v in res) == root or max(v for _, v in res) != root:
        continue
    used[(a, b)] = used.get((a, b), 0) + 1
    i = f"t{len(rows):03d}"
    rows.append(f"{i}\t{board.fen()}\n")
    moves_rows.append(f"{i}\t{root}\t{' '.join(f'{m}:{v}' for m, v in res)}\n")
(out / "tb.tsv").write_text("".join(rows))
(out / "tb-moves.tsv").write_text("".join(moves_rows))
keep = [sum(int(x.split(":")[1]) == int(r.split("\t")[1]) for x in r.split("\t")[2].split()) / len(r.split("\t")[2].split()) for r in moves_rows]
print(tries, "tried,", len(used), "signatures used, wins", sum(r.split("\t")[1] == "1" for r in moves_rows),
      "random move keeps the value in", round(sum(keep) / len(keep), 3))
