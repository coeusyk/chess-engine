"""Find and verify the reproduction positions with python-chess (3/4-man tables)."""
import random
import sys

import chess
import chess.syzygy

TB = chess.syzygy.open_tablebase(sys.argv[1])


def show(fen):
    b = chess.Board(fen)
    try:
        print(fen, "| wdl", TB.probe_wdl(b), "dtz", TB.probe_dtz(b), "| hm", b.halfmove_clock)
    except Exception as e:  # noqa: BLE001
        print(fen, "|", type(e).__name__, e)


def mates(board):
    out = []
    for m in board.legal_moves:
        board.push(m)
        if board.is_checkmate():
            out.append(m.uci())
        board.pop()
    return out


print("== clock cases")
for fen in ["8/8/8/8/8/4k3/8/Q3K3 w - - 0 80", "8/8/8/8/8/4k3/8/Q3K3 w - - 98 80",
            "8/8/8/8/8/4k3/8/R3K3 w - - 0 80", "8/8/8/8/8/4k3/8/R3K3 w - - 96 80"]:
    show(fen)
    b = chess.Board(fen)
    print("   mates in 1:", mates(b))

print("== 5-man roots with a mating capture into <=4 men, only one mating move")
rng = random.Random(7)
pieces = [chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN, chess.QUEEN]
found = 0
for _ in range(400000):
    b = chess.Board(None)
    sq = rng.sample(range(64), 5)
    b.set_piece_at(sq[0], chess.Piece(chess.KING, chess.WHITE))
    b.set_piece_at(sq[1], chess.Piece(chess.KING, chess.BLACK))
    # White: rook + one more. Black: one piece.
    b.set_piece_at(sq[2], chess.Piece(chess.ROOK, chess.WHITE))
    b.set_piece_at(sq[3], chess.Piece(rng.choice(pieces[:3]), chess.WHITE))
    b.set_piece_at(sq[4], chess.Piece(chess.ROOK, chess.BLACK))
    if not b.is_valid():
        continue
    mm = mates(b)
    if len(mm) != 1:
        continue
    mv = chess.Move.from_uci(mm[0])
    if not b.is_capture(mv):
        continue
    # Another winning capture into a TB win must exist, so that the flat TB score can tie with the mate.
    others = []
    for m in b.legal_moves:
        if m != mv and b.is_capture(m):
            b.push(m)
            try:
                if TB.probe_wdl(b) == -2:
                    others.append(m.uci())
            except KeyError:
                pass
            b.pop()
    print(b.fen(), "mate", mm, "other winning captures", others)
    found += 1
    if found >= 6:
        break

print("== 4-man quiet mate in 1")
for fen in ["7k/8/6K1/8/8/8/8/Q7 w - - 0 1", "7k/8/6K1/8/8/8/1R6/8 w - - 0 1", "k7/8/1K6/8/8/8/8/7R w - - 0 1"]:
    show(fen)
    print("   mates in 1:", mates(chess.Board(fen)))
