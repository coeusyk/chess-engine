import chess, random, sys
random.seed(11)
out = []
for ln in open('@WORK@/work/c4/pos/mirror.tsv'):
    out.append(ln.split('\t')[1])
# capture rich random positions: many pieces on few files/ranks, extra queens/rooks, promotions, en passant
def rich():
    while True:
        b = chess.Board(None)
        sq = random.sample(range(64), 24)
        b.set_piece_at(sq[0], chess.Piece(chess.KING, True))
        b.set_piece_at(sq[1], chess.Piece(chess.KING, False))
        k = random.randint(8, 22)
        for i in range(2, 2 + k):
            pt = random.choice([1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5])
            s = sq[i]
            if pt == 1 and chess.square_rank(s) in (0, 7): pt = 5
            b.set_piece_at(s, chess.Piece(pt, random.random() < 0.5))
        b.turn = random.random() < 0.5
        if b.is_valid():
            return b
def epish():
    b = chess.Board()
    for i in range(random.randint(6, 60)):
        ms = list(b.legal_moves)
        if not ms: break
        w = [6 if (b.piece_type_at(m.from_square) == 1) else 1 for m in ms]
        w = [x + (5 if b.is_capture(m) else 0) for x, m in zip(w, ms)]
        b.push(random.choices(ms, w)[0])
    return b
for _ in range(6000):
    out.append(rich().fen(en_passant='legal'))
c = 0
while c < 400:
    b = epish()
    if b.has_legal_en_passant() and b.is_valid():
        out.append(b.fen(en_passant='legal')); c += 1
with open(sys.argv[1], 'w') as f:
    for x in out:
        f.write(x + '\n')
        f.write(chess.Board(x).mirror().fen(en_passant='legal') + '\n')
print(len(out))
