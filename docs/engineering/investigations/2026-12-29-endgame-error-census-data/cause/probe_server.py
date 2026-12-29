import sys, chess, chess.syzygy
tb = chess.syzygy.open_tablebase('@SHARED@/tb/men34')
for line in sys.stdin:
    b = chess.Board(line.strip())
    if b.is_checkmate(): r = 'L'
    elif b.is_stalemate() or b.is_insufficient_material(): r = 'D'
    elif b.castling_rights: r = 'X'
    else:
        try:
            w = tb.probe_wdl(b); r = 'W' if w == 2 else 'L' if w == -2 else 'D'
        except (KeyError, chess.syzygy.MissingTableError):
            r = 'X'
    sys.stdout.write(r + '\n'); sys.stdout.flush()
