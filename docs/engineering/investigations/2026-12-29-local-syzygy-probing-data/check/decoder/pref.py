"""python-chess reference: FEN|... lines -> wdl|dtz per line."""
import sys
import chess, chess.syzygy
tb = chess.syzygy.open_tablebase(sys.argv[1])
for d in sys.argv[2:]:
    tb.add_directory(d)
for line in sys.stdin:
    b = chess.Board(line.split("|", 1)[0].strip())
    try:
        w = tb.probe_wdl(b)
    except (KeyError, chess.syzygy.MissingTableError):
        w = "F"
    try:
        d = tb.probe_dtz(b)
    except (KeyError, chess.syzygy.MissingTableError):
        d = "F"
    print(f"{w}|{d}")
