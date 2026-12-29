#!/usr/bin/env python3
import chess, chess.syzygy
tb = chess.syzygy.open_tablebase('@SHARED@/tb/men34')
for fen in ('8/8/2N5/3r4/8/5k2/7K/8 b - - 82 95', '8/8/2N5/2r5/8/5k2/7K/8 w - - 83 96'):
    b = chess.Board(fen)
    print(fen, 'WDL', tb.probe_wdl(b), 'DTZ', tb.probe_dtz(b), 'clock', b.halfmove_clock)
    for m in b.legal_moves:
        san = b.san(m); b.push(m)
        w = tb.probe_wdl(b)
        if (b.turn and w == -2) or (not b.turn):
            print('   ', san, 'child WDL', w, 'DTZ', tb.probe_dtz(b), 'clock', b.halfmove_clock, 'dtz+clock', abs(tb.probe_dtz(b)) + b.halfmove_clock)
        b.pop()
