import chess, chess.syzygy, random, sys
tb = chess.syzygy.open_tablebase(sys.argv[1])
rng = random.Random(11)

def rnd(pieces):
    b = chess.Board(None)
    for s, p in zip(rng.sample(range(64), len(pieces)), pieces):
        b.set_piece_at(s, chess.Piece.from_symbol(p))
    return b

print("== en passant changes the value (KPvKP)")
found = 0
for _ in range(400000):
    f = rng.randrange(8)
    g = f + rng.choice([-1, 1])
    if not 0 <= g < 8:
        continue
    b = chess.Board(None)
    b.set_piece_at(chess.square(f, 4), chess.Piece.from_symbol("p"))
    b.set_piece_at(chess.square(g, 4), chess.Piece.from_symbol("P"))
    free = [q for q in range(64) if b.piece_at(q) is None and q not in (chess.square(f, 5), chess.square(f, 6))]
    k1, k2 = rng.sample(free, 2)
    b.set_piece_at(k1, chess.Piece.from_symbol("K"))
    b.set_piece_at(k2, chess.Piece.from_symbol("k"))
    b.ep_square = chess.square(f, 5)
    if not b.is_valid() or not b.has_legal_en_passant():
        continue
    with_ep = tb.probe_wdl(b)
    c = b.copy(); c.ep_square = None
    without = tb.probe_wdl(c)
    if with_ep != without:
        print(b.fen(), "wdl", with_ep, "| same placement without ep:", c.fen(), "wdl", without)
        found += 1
        if found == 2:
            break
