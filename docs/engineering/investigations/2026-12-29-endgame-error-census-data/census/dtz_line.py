#!/usr/bin/env python3
"""Follow the chain of boundary positions (|DTZ|+clock == 100) from row 6: print every candidate reply at each level."""
import chess, chess.syzygy
tb = chess.syzygy.open_tablebase('@SHARED@/tb/men34')
def walk(b, depth, path):
    t = abs(tb.probe_dtz(b)) + b.halfmove_clock
    print(' ' * depth, ' '.join(path), 'fen', b.fen(), 'WDL', tb.probe_wdl(b), 'DTZ', tb.probe_dtz(b), 't', t)
    if depth >= 4:
        return
    rows = []
    for m in b.legal_moves:
        san = b.san(m); b.push(m)
        if tb.probe_wdl(b) != 2 and tb.probe_wdl(b) != -2:
            rows.append((san, 'draw', None))
        else:
            rows.append((san, tb.probe_wdl(b), abs(tb.probe_dtz(b)) + b.halfmove_clock))
        b.pop()
    print(' ' * depth, '  replies (move, child WDL, child |DTZ|+clock):', rows)
b = chess.Board('8/8/2N5/2r5/8/5k2/7K/8 w - - 83 96')
walk(b, 0, ['after Rc5'])
b.push_san('Nd8'); walk(b, 1, ['after Rc5', 'Nd8'])
