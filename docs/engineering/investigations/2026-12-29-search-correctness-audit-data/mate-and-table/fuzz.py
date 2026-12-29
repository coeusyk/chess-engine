import sys, random, json, time, chess
from uci import *

def rand_pos(rng, n_extra, clock):
    while True:
        b=chess.Board(None)
        sq=rng.sample(range(64),2+n_extra)
        b.set_piece_at(sq[0],chess.Piece(chess.KING,True))
        b.set_piece_at(sq[1],chess.Piece(chess.KING,False))
        for i in range(n_extra):
            pt=rng.choices([chess.QUEEN,chess.ROOK,chess.BISHOP,chess.KNIGHT,chess.PAWN],[3,3,2,2,4])[0]
            col=rng.random()<0.6
            s=sq[2+i]
            if pt==chess.PAWN and chess.square_rank(s) in (0,7): break
            b.set_piece_at(s,chess.Piece(pt,col))
        else:
            b.turn=rng.random()<0.5
            b.halfmove_clock=clock
            b.fullmove_number=80
            if b.is_valid() and not b.is_game_over() and not b.is_insufficient_material():
                return b

def rand_clock(rng):
    r=rng.random()
    if r<0.2: return 0
    if r<0.25: return 40
    if r<0.45: return rng.randint(80,93)
    return rng.randint(94,99)

def rand_go(rng):
    r=rng.random()
    if r<0.45: return 'go depth %d'%rng.randint(1,9)
    return 'go nodes %d'%rng.choice([100,500,2000,8000,30000])

def rand_heavy(rng):
    while True:
        b=chess.Board(None)
        nx=rng.randint(2,8)
        sq=rng.sample(range(64),2+nx)
        b.set_piece_at(sq[0],chess.Piece(chess.KING,True))
        b.set_piece_at(sq[1],chess.Piece(chess.KING,False))
        ok=True
        for i in range(nx):
            pt=rng.choices([chess.QUEEN,chess.ROOK,chess.BISHOP,chess.KNIGHT,chess.PAWN],[4,3,2,2,4])[0]
            s=sq[2+i]
            if pt==chess.PAWN and chess.square_rank(s) in (0,7): ok=False; break
            b.set_piece_at(s,chess.Piece(pt,rng.random()<0.5))
        if not ok: continue
        b.turn=rng.random()<0.5
        b.halfmove_clock=rng.choice([94,95,96,97,97,98,98,98,99])
        b.fullmove_number=80
        if b.is_valid() and not b.is_game_over() and not b.is_insufficient_material():
            return b

def main(evalt, seed, mode, seconds, out):
    rng=random.Random(seed)
    e=Eng(evalt, hash_mb=rng.choice([1,2,16]))
    t0=time.time(); n=0; nm=0
    with open(out,'a') as f:
        def rec(fen,moves,go,lines):
            nonlocal nm
            best=lines[-1].split()[1]
            infos=parse(lines)
            for i,r in enumerate(infos):
                if r['kind']=='mate':
                    nm+=1
                    f.write(json.dumps(dict(ev=evalt,seed=seed,fen=fen,moves=moves,go=go,depth=r['depth'],mate=r['val'],pv=r['pv'],best=best,last=(i==len(infos)-1),mode=mode))+'\n')
        while time.time()-t0<seconds:
            if mode=='hi':
                b=rand_heavy(rng); e.new()
                go=rng.choice(['go depth 1','go depth 1','go depth 2','go depth 3','go depth 5','go nodes 20000'])
                rec(b.fen(en_passant='fen'),[],go,e.go('position fen '+b.fen(en_passant='fen'),go)); n+=1
            elif mode=='cold':
                b=rand_pos(rng, rng.choice([1,2,2,2]), rand_clock(rng))
                e.new()
                go=rand_go(rng)
                rec(b.fen(en_passant='fen'),[],go,e.go('position fen '+b.fen(en_passant='fen'),go)); n+=1
            elif mode=='warm':
                # play a sequence with a warm table
                b=rand_pos(rng, rng.choice([2,2,2,3,4,5]), rand_clock(rng) if rng.random()<0.7 else rng.randint(60,90))
                e.new()
                root=b.fen(en_passant='fen'); moves=[]
                for ply in range(30):
                    go=rand_go(rng)
                    lines=e.go('position fen %s%s'%(root,(' moves '+' '.join(moves)) if moves else ''),go)
                    rec(root,list(moves),go,lines); n+=1
                    best=lines[-1].split()[1]
                    if best in ('0000',): break
                    mv=chess.Move.from_uci(best)
                    if mv not in b.legal_moves:
                        f.write(json.dumps(dict(ILLEGAL=True,fen=root,moves=moves,go=go,best=best))+'\n'); break
                    if rng.random()<0.25: mv=rng.choice(list(b.legal_moves))
                    b.push(mv); moves.append(mv.uci())
                    if b.is_game_over(claim_draw=True): break
            if n%200<5: f.flush()
    e.close()
    print('searches',n,'mate lines',nm,'eval',evalt,'mode',mode)
if __name__=='__main__':
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4]), sys.argv[5])
