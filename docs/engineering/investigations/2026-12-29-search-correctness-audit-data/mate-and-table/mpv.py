import sys, random, json, time, chess
from uci import *
from fuzz import rand_pos, rand_clock, rand_heavy
def main(evalt, seed, mode, seconds, out):
    rng=random.Random(seed)
    e=Eng(evalt, hash_mb=rng.choice([1,16]))
    if mode=='mpv': e.send('setoption name MultiPV value 4')
    if mode=='smp': e.send('setoption name Threads value 4')
    e.send('isready'); e.until('readyok')
    t0=time.time(); n=0; nm=0
    with open(out,'a') as f:
        while time.time()-t0<seconds:
            # sequences with a warm table, endgames, moderate clocks
            b=rand_pos(rng, rng.choice([2,2,3,4,5]), rng.choice([0,0,40,70,85,90,94,97]))
            e.new(); root=b.fen(en_passant='fen'); moves=[]
            for ply in range(24):
                go=rng.choice(['go depth %d'%rng.randint(2,9),'go nodes %d'%rng.choice([20,200,2000,20000])])
                sm=None
                if mode=='sm':
                    legal=[m.uci() for m in b.legal_moves]
                    sm=rng.sample(legal,min(len(legal),rng.randint(1,3)))
                    go=go+' searchmoves '+' '.join(sm)
                lines=e.go('position fen %s%s'%(root,(' moves '+' '.join(moves)) if moves else ''),go); n+=1
                best=lines[-1].split()[1]
                infos=parse(lines)
                for i,r in enumerate(infos):
                    if r['kind']=='mate':
                        nm+=1
                        f.write(json.dumps(dict(ev=evalt,seed=seed,fen=root,moves=moves,go=go,depth=r['depth'],mate=r['val'],pv=r['pv'],mpv=r['multipv'],best=best,last=(i==len(infos)-1),mode=mode))+'\n')
                if best=='0000': break
                mv=chess.Move.from_uci(best)
                if mv not in b.legal_moves or (sm and best not in sm):
                    f.write(json.dumps(dict(ILLEGAL=True,fen=root,moves=moves,go=go,best=best,infos=[x['line'] for x in infos][-4:]))+'\n')
                    if mv not in b.legal_moves: break
                if rng.random()<0.3: mv=rng.choice(list(b.legal_moves))
                b.push(mv); moves.append(mv.uci())
                if b.is_game_over(claim_draw=True): break
            f.flush()
    e.close(); print('searches',n,'mate lines',nm,mode,evalt)
if __name__=='__main__':
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4]), sys.argv[5])
