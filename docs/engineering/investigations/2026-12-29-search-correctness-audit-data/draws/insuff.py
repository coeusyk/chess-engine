import chess, random, subprocess, collections, itertools
rng = random.Random(7)
def mk(w, bl):
    while True:
        b = chess.Board(None)
        sq = rng.sample(range(64), 2 + len(w) + len(bl))
        b.set_piece_at(sq[0], chess.Piece(chess.KING, True)); b.set_piece_at(sq[1], chess.Piece(chess.KING, False))
        for i, p in enumerate(w): b.set_piece_at(sq[2+i], chess.Piece(p, True))
        for i, p in enumerate(bl): b.set_piece_at(sq[2+len(w)+i], chess.Piece(p, False))
        b.turn = rng.random() < .5
        if b.is_valid(): return b
combos = []
for n in range(0, 4):
    combos += list(itertools.combinations_with_replacement([chess.KNIGHT, chess.BISHOP], n))
extra = [(chess.PAWN,), (chess.ROOK,), (chess.QUEEN,)]
boards = []
for w in combos + extra:
    for bl in combos + extra:
        if len(w) + len(bl) > 4: continue
        for _ in range(400):
            boards.append((w, bl, mk(w, bl)))
ops = []
for _, _, b in boards: ops += ["NEW " + b.fen(), "Q"]
p = subprocess.run(["java", "-cp", "@WORK@/work/c2/java:@WORK@/wt/c2/engine-core/target/classes", "DrawHarness"], input="\n".join(ops)+"\n", capture_output=True, text=True)
lines = [l for l in p.stdout.split("\n") if l]
assert len(lines) == len(boards), (len(lines), len(boards), p.stderr[-1000:])
res = collections.Counter(); ex = {}
def nm(x): return "".join(chess.piece_symbol(i).upper() for i in x) or "-"
for (w, bl, b), l in zip(boards, lines):
    got = int(l.split(";")[6]); exp = int(b.is_insufficient_material())
    if got != exp:
        k = (nm(w), nm(bl), got, exp); res[k] += 1; ex.setdefault(k, b.fen())
print("positions", len(boards))
for k, v in sorted(res.items()): print(k, v, ex[k])
