"""Fresh positions, judged by Syzygy. Usage: python sample.py SYZYGY_DIR > positions.tsv (id, FEN, moves that keep the outcome)"""
import random, sys, chess, chess.syzygy
rng = random.Random(530001)
out = []
with chess.syzygy.open_tablebase(sys.argv[1]) as t:
    def val(b):
        if b.is_checkmate(): return -2
        if b.is_stalemate() or b.is_insufficient_material(): return 0
        return t.probe_wdl(b)
    def place(pieces):
        while True:
            b = chess.Board(None)
            for (kind, white), s in zip(pieces, rng.sample(range(64), len(pieces))):
                b.set_piece_at(s, chess.Piece(kind, white))
            b.turn = rng.random() < .5
            if b.is_valid() and not b.is_game_over() and not (b.pawns & chess.BB_BACKRANKS): return b
    def sample(name, pieces, n, pick):
        seen = set(); flip = False
        while len(seen) < n:
            b = place(pieces)
            if flip: b = b.mirror()
            v = val(b)
            if v < 0 or b.fen() in seen: continue
            keep = []
            for m in list(b.legal_moves):
                b.push(m); ok = val(b) == -v; b.pop()
                if ok: keep.append(m)
            if len(keep) == b.legal_moves.count() or not pick(b, v, keep): continue
            seen.add(b.fen()); flip = not flip
            print(f"{name} {'win' if v == 2 else 'draw'}|{len(seen)}\t{b.fen()}\t{' '.join(m.uci() for m in keep)}")
    K = [(6, True), (6, False)]
    sample("KPK", K + [(1, True)], 300, lambda b, v, k: len(k) == 1)
    # four pieces, one outcome-keeping move, and a legal move that leads into king and pawn against king
    def into(b, v, k):
        if len(k) != 1: return False
        for m in b.legal_moves:
            if b.is_capture(m):
                b.push(m); pawns = chess.popcount(b.occupied) == 3 and chess.popcount(b.pawns) == 1; b.pop()
                if pawns: return True
        return False
    for name, extra in (("KPKP", (1, False)), ("KPKN", (2, False)), ("KPKB", (3, False)), ("KPKR", (4, False))):
        sample(name, K + [(1, True), extra], 60, into)
