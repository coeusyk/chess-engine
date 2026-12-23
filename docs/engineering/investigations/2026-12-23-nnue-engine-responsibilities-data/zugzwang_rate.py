"""How often moving is worse than passing, by what the side to move has, from the tablebases alone. No engine.

    python -I zugzwang_rate.py SYZYGY_DIR PGN [PGN ...]

A position counts as a zugzwang when the side to move is not in check and its tablebase outcome is worse than the outcome of the same position with the other side to move.
That is the case in which null move pruning is wrong whatever the evaluation says. Counted over every different position with 4 or 5 men of finished games.
"""
import collections
import sys
from concurrent.futures import ProcessPoolExecutor

import chess
import chess.pgn
import chess.syzygy

GROUPS = ("pawns only", "one knight", "one bishop", "two minors", "one rook", "one queen")
tables = None


def value(board):
    w = tables.probe_wdl(board)
    return 1 if w == 2 else -1 if w == -2 else 0


def zugzwang(board):
    """None when passing is not possible, otherwise whether moving is worse than passing."""
    if board.is_check() or not any(board.legal_moves):
        return None
    now = value(board)
    other = board.copy(stack=False)
    other.turn, other.ep_square = not board.turn, None
    if not other.is_valid():
        return None
    return now < -value(other)


def group_of(board):
    mine = board.occupied_co[board.turn]
    minors, heavy, pawns = chess.popcount(mine & (board.knights | board.bishops)), chess.popcount(mine & (board.rooks | board.queens)), mine & board.pawns
    if heavy:
        return None if heavy > 1 or minors else "one rook" if mine & board.rooks else "one queen"
    if minors == 1:
        return "one knight" if mine & board.knights else "one bishop"
    return "two minors" if minors else "pawns only" if pawns else None


def played(job):
    global tables
    path, pgn, part, parts = job
    tables, c, seen, k = chess.syzygy.open_tablebase(path), collections.Counter(), set(), -1
    with open(pgn, encoding="utf-8", errors="replace") as f:
        while True:
            k += 1
            if k % parts != part:
                if not chess.pgn.skip_game(f):
                    return c
                continue
            game = chess.pgn.read_game(f)
            if game is None:
                return c
            board = game.board()
            for move in game.mainline_moves():
                board.push(move)
                if chess.popcount(board.occupied) in (4, 5) and not board.castling_rights and board.epd() not in seen:
                    seen.add(board.epd())
                    g = group_of(board)
                    z = zugzwang(board) if g else None
                    if z is not None:
                        c[g, z] += 1


def table(title, c):
    print(title)
    for g in GROUPS:
        n, z = c[g, True] + c[g, False], c[g, True]
        print(f"  {g:11} {n:7} positions, zugzwang {z:5} = {100 * z / n if n else 0:.2f} percent")


def main():
    path, *pgns = sys.argv[1:]
    with ProcessPoolExecutor(6) as pool:
        table("positions of finished games, 4 and 5 men:", sum(pool.map(played, [(path, p, i, 3) for p in pgns for i in range(3)]), collections.Counter()))


if __name__ == "__main__":
    tables = chess.syzygy.open_tablebase(sys.argv[1])
    assert zugzwang(chess.Board("8/3k4/8/3K4/3P4/8/8/8 w - - 0 1")) is True  # opposition: White to move draws, Black to move loses
    assert zugzwang(chess.Board("8/4K3/8/8/4Q3/8/1p6/k7 w - - 0 1")) is False
    main()
