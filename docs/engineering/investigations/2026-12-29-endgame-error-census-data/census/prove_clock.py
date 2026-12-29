#!/usr/bin/env python3
"""Proof search for the two rows where the simple DTZ rule (win if |DTZ|+clock <= 100) and pass 2 disagree.
Exact search to the fifty-move limit; WDL tables only prune moves that give the win away."""
import chess, chess.syzygy, functools
tb = chess.syzygy.open_tablebase('@SHARED@/tb/men34')

def zeroed_still_won(b):   # position after a zeroing move, clock 0, seen from the side to move = the defender
    if b.is_checkmate():
        return True
    if b.is_stalemate() or b.is_insufficient_material():
        return False
    return tb.probe_wdl(b) == -2

@functools.lru_cache(maxsize=None)
def winner(epd, left):     # side to move is the winner; can it force mate or a winning zeroing move within `left` plies?
    if left <= 0:
        return False
    b = chess.Board(epd + ' 0 1')
    for m in b.legal_moves:
        z = b.is_zeroing(m)
        b.push(m)
        if b.is_checkmate():
            r = True
        elif z:
            r = zeroed_still_won(b)
        elif b.is_stalemate() or tb.probe_wdl(b) != -2:
            r = False
        else:
            r = defender(b.epd(), left - 1)
        b.pop()
        if r:
            return True
    return False

@functools.lru_cache(maxsize=None)
def defender(epd, left):   # side to move is the defender; is it lost within `left` plies whatever it plays?
    b = chess.Board(epd + ' 0 1')
    if b.is_checkmate():
        return True
    if left <= 0 or b.is_stalemate():
        return False
    for m in b.legal_moves:
        z = b.is_zeroing(m)
        b.push(m)
        if z:          # the defender zeroes: the clock restarts for the winner
            r = not b.is_insufficient_material() and not b.is_stalemate() and tb.probe_wdl(b) == 2
        else:
            r = winner(b.epd(), left - 1)
        b.pop()
        if not r:
            return False
    return True

for label, fen, who in (('row 6, after Rc5 (White to move, clock 83)', '8/8/2N5/2r5/8/5k2/7K/8 w - - 83 96', defender),
                        ('row 6, before Rc5 (Black to move, clock 82)', '8/8/2N5/3r4/8/5k2/7K/8 b - - 82 95', winner)):
    b = chess.Board(fen)
    print(label, 'fen', fen, 'DTZ', tb.probe_dtz(b), 'proved win within', 100 - b.halfmove_clock, 'plies:', who(b.epd(), 100 - b.halfmove_clock))
