import chess, random, sys
random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 4)
repo = '@WORK@/wt/c4'
out = []
def add(b, tag):
    if not b.is_valid() or b.is_game_over(claim_draw=False):
        return False
    out.append((tag, b.fen(en_passant='legal'), b.mirror().fen(en_passant='legal')))
    return True

# random playouts biased to captures, checks, promotions
def playout(n):
    b = chess.Board()
    for i in range(n):
        ms = list(b.legal_moves)
        if not ms: break
        w = []
        for m in ms:
            x = 1.0
            if b.is_capture(m): x += 3
            if m.promotion: x += 4
            if b.gives_check(m): x += 1
            w.append(x)
        b.push(random.choices(ms, w)[0])
    return b
c = 0
while c < 220:
    if add(playout(random.randint(8, 90)), 'playout'): c += 1
# real game positions
for path, k in [(repo + '/data/quiet-labeled-augmented.epd', 160), (repo + '/data/wdl-selfplay.epd', 120)]:
    lines = open(path).read().splitlines()
    random.shuffle(lines)
    got = 0
    for ln in lines:
        p = ln.split()
        if len(p) < 4: continue
        try:
            b = chess.Board(' '.join(p[:4]) + ' 0 1')
        except Exception:
            continue
        if add(b, 'real'): got += 1
        if got >= k: break
# tactical suites
for path in [repo + '/engine-core/src/test/resources/regression/wac.epd', repo + '/engine-core/src/test/resources/tactical/mate_2_3_50.epd']:
    for ln in open(path).read().splitlines():
        p = ln.split()
        if len(p) >= 4:
            try:
                add(chess.Board(' '.join(p[:4]) + ' 0 1'), 'tactic')
            except Exception:
                pass
# few piece endgames
def rand_end():
    while True:
        b = chess.Board(None)
        sq = random.sample(range(64), 8)
        b.set_piece_at(sq[0], chess.Piece(chess.KING, True))
        b.set_piece_at(sq[1], chess.Piece(chess.KING, False))
        n = random.choice([1, 2, 2, 3, 4])
        for i in range(n):
            pt = random.choice([chess.PAWN, chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN])
            s = sq[2 + i]
            if pt == chess.PAWN and chess.square_rank(s) in (0, 7): pt = chess.KNIGHT
            b.set_piece_at(s, chess.Piece(pt, random.random() < 0.5))
        b.turn = random.random() < 0.5
        if b.is_valid() and not b.is_game_over():
            return b
c = 0
while c < 160:
    if add(rand_end(), 'endgame'): c += 1
with open(sys.argv[1], 'w') as f:
    for t in out:
        f.write('\t'.join(t) + '\n')
print(len(out))
