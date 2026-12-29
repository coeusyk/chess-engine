import chess, random
rng=random.Random(5); out=[]
corner=[chess.A8,chess.B8,chess.A7,chess.H8,chess.G8,chess.H7]
while len(out)<4000:
    b=chess.Board(None)
    bk=rng.choice(corner); b.set_piece_at(bk,chess.Piece(chess.KING,False))
    free=[s for s in range(64) if s!=bk]; rng.shuffle(free)
    def put(sym):
        p=chess.Piece.from_symbol(sym)
        for s in free:
            if b.piece_at(s): continue
            if p.piece_type==chess.PAWN and chess.square_rank(s) in (0,7): continue
            b.set_piece_at(s,p); return
    n=rng.choice([7,8])-2
    put("K")
    # S (black) keeps one or two loose pieces to give away; P (white) has the heavy material
    mine=rng.choice([["r","r"],["q"],["r"],["q","r"],["r","n"],["q","n"]])
    for s in mine: put(s)
    rest=n-len(mine)
    for i in range(rest): put(rng.choice(["Q","R","P","P","B","N"]))
    b.turn=False
    if b.is_valid() and not b.is_check() and not b.is_game_over(): out.append(b.fen())
print("\n".join(out))
