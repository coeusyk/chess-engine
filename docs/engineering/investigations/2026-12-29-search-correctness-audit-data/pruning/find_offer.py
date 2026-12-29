import chess, chess.engine, random, sys, time
exec(open('@WORK@/work/c4/uci.py').read())
random.seed(int(sys.argv[1]))
sf = chess.engine.SimpleEngine.popen_uci('@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2')
jar = E()
def offers(b, m):
    if b.piece_type_at(m.from_square) != chess.QUEEN or b.is_capture(m): return False
    b.push(m)
    ok = False
    for r in b.legal_moves:
        if r.to_square == m.to_square and b.piece_type_at(r.from_square) == chess.QUEEN:
            b.push(r)
            if any(x.to_square == r.to_square for x in b.legal_moves): ok = True
            b.pop()
            break
    b.pop()
    return ok
def rnd():
    while True:
        b = chess.Board(None)
        pieces = [(chess.KING, True), (chess.KING, False), (chess.QUEEN, True), (chess.QUEEN, False), (chess.ROOK, True), (chess.ROOK, False)]
        for c in (True, False):
            for _ in range(random.randint(3, 6)): pieces.append((chess.PAWN, c))
            for _ in range(random.randint(0, 2)): pieces.append((random.choice([chess.KNIGHT, chess.BISHOP, chess.ROOK]), c))
        used = set()
        ok = True
        for pt, c in pieces:
            for t in range(20):
                if pt == chess.PAWN:
                    s = chess.square(random.randint(0, 7), random.choice([1, 2, 3] if c else [4, 5, 6]))
                elif pt == chess.KING:
                    s = chess.square(random.choice([0, 1, 2, 6, 7]), 0 if c else 7)
                else:
                    s = random.randrange(64)
                if s not in used: break
            else:
                ok = False; break
            used.add(s); b.set_piece_at(s, chess.Piece(pt, c))
        b.turn = True
        if ok and b.is_valid(): return b
t0 = time.time(); cand = hit = 0
while time.time() - t0 < 110 and hit < 6:
    b = rnd()
    om = [m for m in b.legal_moves if offers(b, m)]
    if not om: continue
    quick = sf.analyse(b, chess.engine.Limit(depth=8))
    if not quick.get('pv') or quick['pv'][0] not in om: continue
    info = sf.analyse(b, chess.engine.Limit(depth=12), multipv=2)
    if len(info) < 2 or info[0]['pv'][0] not in om: continue
    s1 = info[0]['score'].pov(b.turn).score(mate_score=100000); s2 = info[1]['score'].pov(b.turn).score(mate_score=100000)
    if not (-100 <= s1 <= 900 and s1 - s2 >= 300): continue
    cand += 1
    best = info[0]['pv'][0].uci()
    res = []
    for d in (1, 2, 3, 4):
        out = jar.go(b.fen(), 'depth %d' % d)
        sc = [l for l in out if l.startswith('info') and ' score ' in l][-1].split()
        res.append((d, out[-1].split()[1], sc[sc.index('score') + 1], sc[sc.index('score') + 2]))
    if all(r[1] != best for r in res[:3]):
        hit += 1
        print('HIT best', best, s1, 'second', info[1]['pv'][0].uci(), s2, 'jar', res, '|', b.fen(), flush=True)
print('candidates', cand, 'hits', hit)
jar.quit(); sf.quit()
