import random, chess
rng = random.Random(60061)
types = dict(P=1, N=2, B=3, R=4, Q=5, K=6)
for name in ("KNNvKP", "KBBvKQ", "KQPvKQ", "KBBvKN", "KNNvKQ", "KBPvKN", "KNPvKQ", "KRPvKQ"):
    w, b = name.split("v")
    n = 0
    while n < 25000:
        pieces = [(c, True) for c in w] + [(c, False) for c in b]
        brd = chess.Board(None)
        used = set()
        for c, col in pieces:
            while True:
                s = chess.square(rng.randrange(8), rng.randrange(1, 7)) if c == "P" else rng.randrange(64)
                if s not in used:
                    break
            used.add(s)
            brd.set_piece_at(s, chess.Piece(types[c], col))
        if rng.random() < 0.5:
            brd = brd.mirror()
        brd.turn = rng.random() < 0.5
        if brd.is_valid():
            n += 1
            print(brd.fen() + "|c|" + name)
