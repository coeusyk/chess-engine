import chess, random, sys
from rootdraw import Engine, gen_history, FENS
rng=random.Random(int(sys.argv[1])); e=Engine()
checked=0; flagged=[]; pos_n=0
while pos_n<120:
    fen=rng.choice(FENS[:5]); b,moves=gen_history(rng,fen,24)
    if not any(b.legal_moves): continue
    cands=[]
    for m in b.legal_moves:
        c=b.copy(); c.push(m)
        if c.is_repetition(2) and not c.is_repetition(3) and c.halfmove_clock<90:
            # opponent has no immediate third repetition, mate or material draw
            bad=False
            for r in c.legal_moves:
                d=c.copy(); d.push(r)
                if d.is_repetition(3) or d.is_stalemate() or d.is_insufficient_material(): bad=True; break
            if not bad: cands.append(m.uci())
    if not cands: continue
    pos_n+=1
    res,best=e.scores(f"position fen {fen} moves {' '.join(moves)}",4)
    top=res.get(4,{})
    for mv in cands:
        if mv in top:
            checked+=1
            if top[mv][:2]==('cp',0): flagged.append((fen,moves,mv))
print("positions",pos_n,"second-occurrence children checked",checked,"scored exactly 0:",len(flagged))
for f in flagged[:5]: print(f[0],' '.join(f[1]),f[2])
