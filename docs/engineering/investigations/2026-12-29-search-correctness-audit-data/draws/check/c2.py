import chess, itertools, time
# independent oracle: enumerate every placement of K, k and two light-square bishops; is any one checkmate?
light=[s for s in range(64) if (chess.square_file(s)+chess.square_rank(s))%2==1]
b=chess.Board(None); mates=0; n=0; t=time.time()
# board symmetry: black king restricted to files a-d (mirroring files swaps colours, both bishop colours are covered by running both)
both=[light,[s for s in range(64) if s not in light]]
for sqs in both:
    for bk in [s for s in range(64) if chess.square_file(s)<4 and chess.square_rank(s)<4 and chess.square_file(s)>=chess.square_rank(s)-3]:
        for b1,b2 in itertools.combinations(sqs,2):
            if bk in (b1,b2): continue
            # black king must be attacked by a bishop to be mated
            if not (chess.BB_DIAG_ATTACKS[bk][0] if False else True): pass
            if chess.square_distance(bk,b1)==0: continue
            dk=lambda s: abs(chess.square_file(s)-chess.square_file(bk))==abs(chess.square_rank(s)-chess.square_rank(bk))
            if not (dk(b1) or dk(b2)): continue
            for wk in range(64):
                if wk in (bk,b1,b2) or chess.square_distance(wk,bk)<2: continue
                b.clear_board()
                b.set_piece_at(bk,chess.Piece(chess.KING,False)); b.set_piece_at(wk,chess.Piece(chess.KING,True))
                b.set_piece_at(b1,chess.Piece(chess.BISHOP,True)); b.set_piece_at(b2,chess.Piece(chess.BISHOP,True))
                b.turn=False; n+=1
                if b.is_checkmate(): mates+=1
print("positions with black in bishop-line of fire:",n,"checkmates:",mates,"seconds",round(time.time()-t))
