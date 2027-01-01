import chess, chess.engine
e = chess.engine.SimpleEngine.popen_uci('@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2')
for fen, moves in [("k7/B5p1/2ppp3/3Qrn2/P5P1/5P1B/1Pq5/3R3K w - - 0 1", ['d5d2', 'd5d3']),
                   ("k4B2/2p5/p7/1p1p4/2R2P2/P1P1rP1R/3QP1P1/2K2q2 w - - 0 1", ['d2d1', 'c1c2'])]:
    b = chess.Board(fen)
    for m in moves:
        i = e.analyse(b, chess.engine.Limit(depth=16), root_moves=[chess.Move.from_uci(m)])
        print(fen.split()[0], m, i['score'].pov(b.turn), flush=True)
e.quit()
