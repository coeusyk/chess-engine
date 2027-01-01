# TB-oracle: 4-man positions at clock 96-98 where the side to move has a move that keeps a 50-move win.
import chess, chess.syzygy, random, sys, uci, time
tb=chess.syzygy.open_tablebase('@SHARED@/tb/men34')
def after_wins(c):
    # c: position after our move; True if we (the side that just moved) still force a 50-move win.
    if c.is_checkmate(): return True
    if c.is_stalemate() or c.is_insufficient_material(): return False
    if c.halfmove_clock==0: return tb.probe_wdl(c)==-2
    if c.halfmove_clock>=100: return False
    for r in list(c.legal_moves):
        c.push(r); ok=mover_wins(c); c.pop()
        if not ok: return False
    return True
def mover_wins(c):
    if c.is_checkmate() or c.is_stalemate() or c.is_insufficient_material(): return False
    if c.halfmove_clock>=100: return False
    if c.halfmove_clock==0: return tb.probe_wdl(c)==2
    for m in list(c.legal_moves):
        c.push(m); ok=after_wins(c); c.pop()
        if ok: return True
    return False
def keeps(b,m):
    c=b.copy(stack=False); c.push(m); return after_wins(c)
def gen(rng):
    while True:
        b=chess.Board(None)
        sq=rng.sample(range(64),4)
        b.set_piece_at(sq[0],chess.Piece(chess.KING,True)); b.set_piece_at(sq[1],chess.Piece(chess.KING,False))
        b.set_piece_at(sq[2],chess.Piece(rng.choice([chess.QUEEN,chess.QUEEN,chess.ROOK]),True))
        b.set_piece_at(sq[3],chess.Piece(rng.choice([chess.ROOK,chess.BISHOP,chess.KNIGHT,chess.QUEEN]),False))
        b.turn=True; b.halfmove_clock=rng.choice([96,97,98,98]); b.fullmove_number=90
        if not b.is_valid() or b.is_game_over(): continue
        good=[m for m in b.legal_moves if keeps(b,m)]
        if good: return b,good
def main(seed,N,depth):
    rng=random.Random(seed); cases=[gen(rng) for _ in range(N)]
    for ev in ['Classical','NNUE']:
        e=uci.Eng(ev,hash_mb=16); lost=0; mates=0; ex=[]
        for b,good in cases:
            e.new(); lines=e.go('position fen '+b.fen(),'go depth %d'%depth)
            best=chess.Move.from_uci(lines[-1].split()[1]); inf=uci.parse(lines)
            if best not in good:
                lost+=1
                if inf[-1]['kind']=='mate' and inf[-1]['val']>0: mates+=1
                if len(ex)<3: ex.append((b.fen(),best.uci(),[m.uci() for m in good][:3],inf[-1]['kind'],inf[-1]['val']))
        print(ev,'positions',N,'win thrown',lost,'of which with a false mate claim',mates,ex,flush=True)
        e.close()
main(int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))
