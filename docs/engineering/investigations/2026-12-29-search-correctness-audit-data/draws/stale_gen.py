import chess, random, subprocess, sys, time
SF="@SHARED@/sf/stockfish/stockfish-ubuntu-x86-64-avx2"
rng=random.Random(int(sys.argv[1]))
p=subprocess.Popen([SF],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
def send(s): p.stdin.write(s+"\n"); p.stdin.flush()
send("setoption name MultiPV value 2")
def analyse(f, depth):
    send("ucinewgame"); send("position fen "+f); send(f"go depth {depth}")
    last={}
    for l in p.stdout:
        t=l.split()
        if 'multipv' in t and 'score' in t and 'pv' in t and 'lowerbound' not in t and 'upperbound' not in t:
            i=t.index('multipv'); s=t.index('score'); v=t.index('pv')
            last[t[i+1]]=(t[s+1],int(t[s+2]),t[v+1:])
        if l.startswith('bestmove'): break
    return last
STRUCTS=[ {'g8':'b','f7':'p','h7':'p','f6':'P','h6':'P'},
          {'g8':'b','f7':'p','h7':'p','f6':'P','h6':'P','b8':'b','a7':'p','c7':'p','a6':'P','c6':'P'},
          {'h8':'n','g8':'b','f7':'p','h7':'p','f6':'P','h6':'P'},
          {'g8':'b','f7':'p','h7':'p','f6':'P','h6':'P','a2':'p','a1':'n'}]
found=0; t0=time.time(); tried=0
while time.time()-t0<float(sys.argv[2]) and found<12:
    st=rng.choice(STRUCTS)
    b=chess.Board(None)
    for sq,pc in st.items(): b.set_piece_at(chess.parse_square(sq), chess.Piece.from_symbol(pc))
    free=[s for s in range(64) if not b.piece_at(s)]
    extra=rng.choice(['R','R','Q','RR','RN','RB','BN','NP','RP','QP'])
    sqs=rng.sample(free, 2+len(extra))
    b.set_piece_at(sqs[0], chess.Piece.from_symbol('k')); b.set_piece_at(sqs[1], chess.Piece.from_symbol('K'))
    for s,c in zip(sqs[2:],extra): b.set_piece_at(s, chess.Piece.from_symbol(c))
    b.turn=chess.WHITE
    if not b.is_valid() or b.is_check(): continue
    tried+=1
    r=analyse(b.fen(),10)
    if '1' not in r or r['1'][0]!='cp' or r['1'][1]!=0: continue
    if '2' in r and not (r['2'][0]=='mate' and r['2'][1]<0) and not (r['2'][0]=='cp' and r['2'][1]<-150): continue
    # PV must reach a stalemate of black
    c=b.copy(); ply=None
    for i,m in enumerate(r['1'][2][:12]):
        c.push_uci(m)
        if c.is_stalemate() and c.turn==chess.BLACK: ply=i+1; break
    if ply is None or ply<3: continue
    r2=analyse(b.fen(),24)
    if r2.get('1',('',1,[]))[:2]!=('cp',0): continue
    if '2' in r2 and not (r2['2'][0]=='mate' and r2['2'][1]<0) and not (r2['2'][0]=='cp' and r2['2'][1]<-150): continue
    found+=1
    print(f"{b.fen()} | ply={ply} pv={' '.join(r2['1'][2][:ply])} | second={r2.get('2',(None,None,[None]))[:2]}", flush=True)
print("tried",tried,"found",found, file=sys.stderr)
send("quit")
