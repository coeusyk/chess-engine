import chess, chess.syzygy, sys
TB = chess.syzygy.open_tablebase(sys.argv[1])
for fen in ["4k3/8/8/8/8/4K3/4P3/8 w - - 0 1", "8/8/8/4k3/8/8/4P3/4K3 w - - 0 1", "8/2k5/8/8/8/8/3PK3/8 w - - 0 1", "1k6/8/8/8/8/8/6PK/8 w - - 0 1", "8/8/8/3k4/8/8/K5P1/8 w - - 0 1"]:
    b = chess.Board(fen); print(fen, "wdl", TB.probe_wdl(b), "dtz", TB.probe_dtz(b))
