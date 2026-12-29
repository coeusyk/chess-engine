import chess, random, sys, subprocess
from uci_run import JAR

class Engine:
    def __init__(self, ev="Classical", threads=1):
        self.p=subprocess.Popen(["java","--add-modules","jdk.incubator.vector","-jar",JAR],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
        self.send(f"setoption name EvalType value {ev}"); self.send("setoption name MultiPV value 300"); self.send(f"setoption name Threads value {threads}"); self.send("setoption name Hash value 16")
    def send(self,s): self.p.stdin.write(s+"\n"); self.p.stdin.flush()
    def scores(self, pos, depth):
        self.send("ucinewgame"); self.send(pos); self.send(f"go depth {depth}")
        res={}; best=None
        for l in self.p.stdout:
            t=l.split()
            if t[:1]==['info'] and 'score' in t and 'pv' in t:
                d=int(t[t.index('depth')+1]); s=t.index('score'); mv=t[t.index('pv')+1]
                res.setdefault(d,{})[mv]=(t[s+1],int(t[s+2]), int(t[t.index('multipv')+1]) if 'multipv' in t else 1)
            if t[:1]==['bestmove']: best=t[1]; break
        return res,best

def rule_draw(b):
    if b.is_checkmate(): return None
    if b.is_stalemate(): return 'stalemate'
    if b.is_insufficient_material(): return 'material'
    if b.halfmove_clock>=100: return 'fifty'
    if b.is_repetition(3): return 'threefold'
    return None

def pick(rng,b,mine):
    legal=list(b.legal_moves)
    if mine and rng.random()<0.75:
        last=mine[-1]; rev=chess.Move(last.to_square,last.from_square)
        if rev in legal and not b.is_capture(rev) and b.piece_type_at(rev.from_square)!=chess.PAWN: return rev
    quiet=[m for m in legal if not b.is_capture(m) and b.piece_type_at(m.from_square)!=chess.PAWN]
    return rng.choice(quiet or legal)

FENS=["4k3/8/8/8/8/8/8/1Q2K1n1 w - - 0 1","1n2k3/8/8/8/8/8/8/1N1QK3 w - - 0 1","4k3/4p3/8/8/8/8/4P3/Q3K1n1 w - - 0 1",
      "r3k3/8/8/8/8/8/8/3QKB2 w - - 0 1","3rk3/8/8/8/8/8/8/2BQKN2 b - - 0 1","6k1/5p2/6p1/8/8/1q6/5PPP/3R2K1 w - - 0 1"]

def gen_history(rng, fen, maxply):
    b=chess.Board(fen); hist={True:[],False:[]}; moves=[]
    n=rng.randint(6,maxply)
    for i in range(n):
        if b.is_game_over(claim_draw=False): break
        m=pick(rng,b,hist[b.turn]); hist[b.turn].append(m); moves.append(m.uci()); b.push(m)
    return b,moves

def main(seed, n, depth, ev):
    rng=random.Random(seed); e=Engine(ev)
    checked=0; drawkinds={}; fails=[]; positions=0
    while positions<n:
        kind=rng.choice(['rep','rep','fifty','stale'])
        if kind=='rep':
            fen=rng.choice(FENS); b,moves=gen_history(rng,fen,30)
            pos=f"position fen {fen} moves {' '.join(moves)}"
        elif kind=='fifty':
            fen=rng.choice(FENS); b=chess.Board(fen)
            f=fen.split(); f[4]=str(rng.choice([98,99,99,100,101,150])); fen=" ".join(f); b=chess.Board(fen); pos="position fen "+fen
        else:
            # random small position with a stalemating or mating root move
            while True:
                b=chess.Board(None); 
                extra=rng.choice(['Qn','Qb','QNb','Rn','QRn','Qbn','Qr','RRb','Qpp'])
                sq=rng.sample(range(64),2+len(extra))
                b.set_piece_at(sq[0],chess.Piece.from_symbol('K')); b.set_piece_at(sq[1],chess.Piece.from_symbol('k'))
                ok=True
                for s,c in zip(sq[2:],extra):
                    if c in 'pP' and chess.square_rank(s) in (0,7): ok=False
                    b.set_piece_at(s,chess.Piece.from_symbol(c))
                b.turn=chess.WHITE
                if not ok or not b.is_valid() or b.is_game_over(): continue
                if any((b.push(m), b.is_stalemate(), b.pop())[1] for m in list(b.legal_moves)): break
            pos="position fen "+b.fen()
        if not any(b.legal_moves) or len(list(b.legal_moves))<2: continue
        expect={}
        for m in b.legal_moves:
            c=b.copy(); c.push(m)
            if c.is_checkmate(): expect[m.uci()]=('mate',1)
            else:
                k=rule_draw(c)
                if k: expect[m.uci()]=('cp',0); drawkinds[k]=drawkinds.get(k,0)+1
        if not expect: continue
        positions+=1
        res,best=e.scores(pos,depth)
        for d,lines in res.items():
            for mv,(typ,val,idx) in lines.items():
                if mv in expect:
                    checked+=1
                    if (typ,val)!=expect[mv]: fails.append((pos,d,mv,(typ,val),expect[mv],idx))
            # ranking: no drawing move may be ranked below a move scored lower than it
    print("seed",seed,"positions",positions,"draw/mate scores checked",checked,"kinds",drawkinds,"fails",len(fails))
    seen=set()
    for f in fails:
        if f[0] in seen: continue
        seen.add(f[0]); print(f)
        if len(seen)>8: break

if __name__=="__main__": main(int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4])
