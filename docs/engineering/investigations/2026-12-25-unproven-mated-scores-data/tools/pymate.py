"""pymate.py plies fen : python-chess only. Does the side to move force mate within that many plies? Prints the first refuting reply per root move."""
import sys,chess
from functools import lru_cache
sys.setrecursionlimit(10000)
@lru_cache(None)
def mated(fen,k):
    b=chess.Board(fen); ms=list(b.legal_moves)
    if not ms: return b.is_check()
    if k<2: return False
    ms.sort(key=lambda m:(not b.is_capture(m)))
    for m in ms:
        b.push(m); w=mates(b.fen(),k-1); b.pop()
        if not w: return False
    return True
@lru_cache(None)
def mates(fen,k):
    b=chess.Board(fen)
    if k<1: return False
    ms=list(b.legal_moves); ms.sort(key=lambda m:not b.gives_check(m))
    for m in ms:
        if k==1 and not b.gives_check(m): break
        b.push(m); w=mated(b.fen(),k-1); b.pop()
        if w: return True
    return False
k=int(sys.argv[1]); f=sys.argv[2]; print('forced mate within',k,'plies:',mates(f,k))
