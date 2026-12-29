import chess, chess.engine, sys, time
rows = [l.rstrip('\n').split('\t') for l in open(sys.argv[1]) if l.startswith('M\t')]
start = int(sys.argv[2]); t0 = time.time()
e = chess.engine.SimpleEngine.popen_uci('@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2')
e.configure({'Hash': 64})
i = start
while i < len(rows) and time.time() - t0 < 100:
    _, d, am, asc, om, osc, fen = rows[i]
    b = chess.Board(fen)
    res = []
    for m in (am, om):
        info = e.analyse(b, chess.engine.Limit(depth=12), root_moves=[chess.Move.from_uci(m)])
        res.append(info['score'].pov(b.turn).score(mate_score=100000))
    print('\t'.join([str(i), d, am, asc, str(res[0]), om, osc, str(res[1]), fen]), flush=True)
    i += 1
e.quit()
print('upto', i, len(rows), file=sys.stderr)
