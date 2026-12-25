"""Check "the side to move is mated in k" claims with legal moves only, without an engine.

Usage: python verify_claims.py events.tsv [longest distance checked, default 2] > verified.tsv
Needs python-chess. Distances 1 and 2 take minutes. Distances 3 and 4 are too slow in Python and are
printed as UNCHECKED, their verdicts come from the original Java solver (original-verdicts.tsv).

events.tsv is the raw node log: fen, ply, depth, score, alpha, futility skips, losing-capture skips.
The distance follows from the score: k = (100000 + score - ply) / 2. A claim is true when every legal
move of the side to move allows a mate in at most k moves. The fifty-move rule and repetition are
ignored: a draw could only make a true claim false, so no FALSE verdict depends on them.
For a false claim the script prints every legal move that is not mated within the distance.
"""
import sys
from functools import lru_cache

import chess

MATE = 100_000


@lru_cache(maxsize=None)
def mates_in(fen: str, k: int) -> bool:
    """The side to move can force mate in at most k of its own moves."""
    board = chess.Board(fen)
    moves = sorted(board.legal_moves, key=lambda m: not board.gives_check(m))
    for move in moves:
        if k == 1 and not board.gives_check(move):
            break
        board.push(move)
        mated = board.is_checkmate() or (k > 1 and not defences(board.fen(), k - 1))
        board.pop()
        if mated:
            return True
    return False


@lru_cache(maxsize=None)
def defences(fen: str, k: int) -> tuple:
    """Legal moves after which the opponent has no mate in at most k moves. Stalemate counts as one."""
    board = chess.Board(fen)
    if board.is_stalemate():
        return ("stalemate",)
    found = []
    for move in list(board.legal_moves):
        san = board.san(move)
        kind = "capture" if board.is_capture(move) else "quiet"
        board.push(move)
        if not mates_in(board.fen(), k):
            found.append(f"{san}({kind})")
        board.pop()
    return tuple(found)


def main(path: str, longest: int) -> None:
    events = {}
    for line in open(path):
        fen, ply, depth, score, alpha, fut, see = line.rstrip("\n").split("\t")
        k = (MATE + int(score) - int(ply)) // 2
        event = events.setdefault((fen, k), [0, ply, depth, score, alpha, fut, see])
        event[0] += 1
    print("verdict", "mated_in", "times_logged", "ply", "depth", "score", "alpha", "futility_skips",
          "losing_capture_skips", "fen", "defences", sep="\t")
    for (fen, k), event in sorted(events.items(), key=lambda item: item[0][1]):
        saved = defences(fen, k) if k <= longest else ()
        verdict = "UNCHECKED" if k > longest else "FALSE" if saved else "TRUE"
        print(verdict, k, *event, fen, " ".join(saved), sep="\t", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2)
