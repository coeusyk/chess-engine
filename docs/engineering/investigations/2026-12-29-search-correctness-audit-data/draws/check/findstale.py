import chess, random
# own stalemate positions for the null-move case: black (to move, stalemated) is materially ahead
rng=random.Random(3); found=[]
base="b"
for it in range(4000000):
    b=chess.Board(None)
    b.set_piece_at(chess.A1,chess.Piece(chess.KING,False))
    sq=rng.sample([s for s in range(64) if s!=chess.A1],6)
    ks=[chess.Piece(chess.KING,True),chess.Piece(chess.BISHOP,False),chess.Piece(chess.PAWN,False),chess.Piece(chess.PAWN,False),chess.Piece(chess.PAWN,True),chess.Piece(chess.PAWN,True)]
    ok=True
    for s,p in zip(sq,ks):
        if p.piece_type==chess.PAWN and chess.square_rank(s) in (0,7): ok=False
        b.set_piece_at(s,p)
    if not ok: continue
    b.turn=False
    if b.is_valid() and b.is_stalemate():
        found.append(b.fen())
        if len(found)>=2: break
print("\n".join(found))
