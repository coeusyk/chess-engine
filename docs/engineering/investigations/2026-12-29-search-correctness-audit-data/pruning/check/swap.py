import chess
V={1:100,2:320,3:330,4:500,5:900,6:20000}
def reply(b,sq):
    best=0
    for m in [m for m in b.legal_moves if m.to_square==sq and b.is_capture(m)]:
        cap=V[b.piece_type_at(sq)]; b.push(m); v=cap-reply(b,sq); b.pop(); best=max(best,v)
    return best
def see(fen,u):
    b=chess.Board(fen); m=chess.Move.from_uci(u); assert b.is_legal(m)
    cap=V[b.piece_type_at(m.to_square)]; b.push(m); return cap-reply(b,m.to_square)
for fen,u in (("1r1q1rk1/Qn4p1/2Rpb2p/1P1q3P/4NB1R/6P1/PP3PK1/8 w - - 2 2",'f4d6'),):
    mir=chess.Board(fen).mirror(); um=u[0]+str(9-int(u[1]))+u[2]+str(9-int(u[3]))
    print(see(fen,u), see(mir.fen(),um), mir.fen(), um)
