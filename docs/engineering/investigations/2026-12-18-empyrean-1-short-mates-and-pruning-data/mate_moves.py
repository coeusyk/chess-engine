"""Moves that force mate within N moves, by plain minimax over legal moves (python-chess). For the short mates only.

    python -I mate_moves.py FEN MOVES N      (MOVES: space-separated UCI moves from FEN, or "-")
"""
import sys
from functools import lru_cache

import chess


def mates_in(board, n):
    """True when the side to move mates within n moves."""
    for move in board.legal_moves:
        board.push(move)
        ok = board.is_checkmate() or (n > 1 and not board.is_game_over() and all_replies_lose(board, n - 1))
        board.pop()
        if ok:
            return True
    return False


def all_replies_lose(board, n):
    for reply in list(board.legal_moves):
        board.push(reply)
        ok = mates_in(board, n)
        board.pop()
        if not ok:
            return False
    return True


if __name__ == "__main__":
    fen, moves, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    b = chess.Board(fen)
    for m in ([] if moves == "-" else moves.split()):
        b.push_uci(m)
    winners = []
    for move in b.legal_moves:
        b.push(move)
        ok = b.is_checkmate() or (n > 1 and all_replies_lose(b, n - 1))
        b.pop()
        if ok:
            winners.append(move.uci())
    print(" ".join(winners) if winners else "none")
