"""Position identity for corpus builds and audits: one rule, standard library only.

Two FEN4 strings (placement, side to move, castling, en passant) name the same position when they differ only by
colour reflection (`mirror_fen4`) or by an en passant square that no legal move can use. A double pawn push always
writes a square, so the same position reached without the push carries `-` and would otherwise key differently.
`normalise_ep` keeps the square only when a pawn of the side to move can capture on it legally: the pushed pawn and
the target square are as the push leaves them, and the capture does not leave the capturing side's own king attacked
(a pawn pinned along a rank, file or diagonal, and a capture that would expose the king, do not count).

Both `classical_corpus.py` (the builder) and `corpus_audit.py` import this module, so a build and its audit apply the
same rule. The rule is checked by the fixtures of `tools/tests/test_position_identity.py` and against the Java move generator
and the engine's own en passant aware hash by `EpDiff.java`, whose run over 23,155 positions with an en passant square
is recorded in `docs/engineering/investigations/2026-12-08-corpus-identity-rebuild.md`.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

_KNIGHT = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
_KING = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
_ROOK = ((-1, 0), (1, 0), (0, -1), (0, 1))
_BISHOP = ((-1, -1), (-1, 1), (1, -1), (1, 1))


def mirror_fen4(fen4: str) -> str:
    """The colour-flipped position: ranks reversed, colours swapped, side to move, castling and en passant swapped."""
    board, side, castling, ep = fen4.split(" ")[:4]
    board = "/".join(rank.swapcase() for rank in reversed(board.split("/")))
    side = "b" if side == "w" else "w"
    if castling != "-":
        castling = "".join(sorted(castling.swapcase(), key="KQkq".index))
    if ep != "-":
        ep = ep[0] + str(9 - int(ep[1]))
    return f"{board} {side} {castling} {ep}"


def _grid(board: str) -> List[List[str]]:
    """8 rows of 8 characters, row 0 is rank 8, empty squares are '.'."""
    return [list("".join("." * int(c) if c.isdigit() else c for c in rank)) for rank in board.split("/")]


def _attacked(g: List[List[str]], r: int, c: int, by_white: bool) -> bool:
    """True when a piece of the given colour attacks square (r, c) on the grid."""
    own = (lambda p: p.isupper()) if by_white else (lambda p: p.islower())
    pawn, knight, king, rook, bishop, queen = ("PNKRBQ" if by_white else "pnkrbq")
    pr = r + 1 if by_white else r - 1          # a white pawn attacks toward row 0, so it sits one row below the target
    for pc in (c - 1, c + 1):
        if 0 <= pr < 8 and 0 <= pc < 8 and g[pr][pc] == pawn:
            return True
    for dr, dc in _KNIGHT:
        if 0 <= r + dr < 8 and 0 <= c + dc < 8 and g[r + dr][c + dc] == knight:
            return True
    for dr, dc in _KING:
        if 0 <= r + dr < 8 and 0 <= c + dc < 8 and g[r + dr][c + dc] == king:
            return True
    for rays, slider in ((_ROOK, rook), (_BISHOP, bishop)):
        for dr, dc in rays:
            rr, cc = r + dr, c + dc
            while 0 <= rr < 8 and 0 <= cc < 8:
                p = g[rr][cc]
                if p != ".":
                    if own(p) and p in (slider, queen):
                        return True
                    break
                rr, cc = rr + dr, cc + dc
    return False


def _find(g: List[List[str]], piece: str) -> Optional[Tuple[int, int]]:
    for r in range(8):
        for c in range(8):
            if g[r][c] == piece:
                return r, c
    return None


def ep_capturable(fen4: str) -> bool:
    """True when the en passant field is '-' or a pawn of the side to move can legally capture on it."""
    board, side, _, ep = fen4.split(" ")[:4]
    if ep == "-":
        return True
    white = side == "w"
    c = ord(ep[0]) - ord("a")
    # white to move: black just pushed, so the target is on rank 6 (row 2) and the pushed pawn on rank 5 (row 3)
    target_rank, tr, pr = ("6", 2, 3) if white else ("3", 5, 4)
    if ep[1] != target_rank or not 0 <= c < 8:
        return False
    g = _grid(board)
    mine, theirs = ("P", "p") if white else ("p", "P")
    if g[pr][c] != theirs or g[tr][c] != ".":
        return False
    for cc in (c - 1, c + 1):
        if not 0 <= cc < 8 or g[pr][cc] != mine:
            continue
        after = [row[:] for row in g]
        after[pr][cc] = after[pr][c] = "."
        after[tr][c] = mine
        king = _find(after, "K" if white else "k")
        if king is None or not _attacked(after, king[0], king[1], by_white=not white):
            return True
    return False


def normalise_ep(fen4: str) -> str:
    """The key with an en passant square no legal capture can use dropped."""
    parts = fen4.split(" ")[:4]
    if parts[3] == "-" or ep_capturable(fen4):
        return " ".join(parts)
    return " ".join(parts[:3] + ["-"])


def canonical_key(fen4: str) -> str:
    """The identity of a position: en passant normalised, then the smaller of the position and its colour mirror."""
    n = normalise_ep(fen4)
    return min(n, mirror_fen4(n))
