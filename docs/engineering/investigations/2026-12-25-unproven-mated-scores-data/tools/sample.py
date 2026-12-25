"""sample.py N SEED out pgn...   one position per decisive game, uniform over the last 16 plies before the end of the recorded moves; duplicates dropped"""
import sys,random,chess.pgn
n,seed,out=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]; rnd=random.Random(seed); rows={}
# late-a: limit 4000, nothing excluded. late-b: limit 9000, the positions of late-a excluded
limit=4000 if seed==495 else 9000; first=set() if seed==495 else {l.split('\t')[0] for l in open('runs/mating.tsv')}
for p in sys.argv[4:]:
    f=open(p,errors='replace'); k=0
    while k<limit:
        g=chess.pgn.read_game(f)
        if g is None: break
        k+=1
        if g.headers.get('Result') not in('1-0','0-1') or g.errors: continue
        nodes=list(g.mainline()); 
        if len(nodes)<20: continue
        b=nodes[-1-rnd.randrange(0,16)].board()
        if b.fen() in first or b.is_game_over() or b.legal_moves.count()<2: continue
        rows.setdefault(b.fen(),g.headers['Result'])
r=sorted(rows.items()); rnd.shuffle(r); open(out,'w').write(''.join(f'{a}\t{b}\n' for a,b in r[:n])); print(len(rows),'candidates,',min(n,len(r)),'written')
