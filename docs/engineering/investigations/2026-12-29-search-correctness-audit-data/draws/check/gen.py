import chess, random, sys
def gen(spec_w, spec_b, n, seed, turn=None):
    rng=random.Random(seed); out=[]
    while len(out)<n:
        b=chess.Board(None)
        pcs=[chess.Piece(chess.KING,True),chess.Piece(chess.KING,False)]+[chess.Piece.from_symbol(c) for c in spec_w]+[chess.Piece.from_symbol(c) for c in spec_b]
        sq=rng.sample(range(64),len(pcs))
        ok=True
        for s,p in zip(sq,pcs):
            if p.piece_type==chess.PAWN and chess.square_rank(s) in (0,7): ok=False
            b.set_piece_at(s,p)
        if not ok: continue
        b.turn = rng.random()<.5 if turn is None else turn
        if b.is_valid() and not b.is_check() and not b.is_game_over(): out.append(b.fen())
    return out
if __name__=="__main__":
    for f in gen(sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4])): print(f)
