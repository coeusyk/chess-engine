import chess, random, sys
from rootdraw import Engine, rule_draw
rng=random.Random(int(sys.argv[1])); e=Engine(); e.send("setoption name MultiPV value 300")
done=0; checked=0; fails=[]; lens=[]
while done<12:
    b=chess.Board("r3k2r/pppppppp/1nb2bn1/8/8/1NB2BN1/PPPPPPPP/R3K2R w KQkq - 0 1"); moves=[]; hist={True:[],False:[]}
    target=rng.randint(700,1800)
    while len(moves)<target:
        legal=list(b.legal_moves)
        if not legal or b.is_insufficient_material(): break
        mine=hist[b.turn]; m=None
        r=rng.random()
        if mine and r<0.55:
            last=mine[-1]; rev=chess.Move(last.to_square,last.from_square)
            if rev in legal and not b.is_zeroing(rev): m=rev
        if m is None:
            quiet=[x for x in legal if not b.is_zeroing(x)]
            zer=[x for x in legal if b.is_zeroing(x) and not x.promotion]
            if quiet and (b.halfmove_clock<80 or not zer) and not (zer and rng.random()<0.01): m=rng.choice(quiet)
            else: m=rng.choice(zer or legal)
        b.push(m); hist[not b.turn].append(m); moves.append(m.uci())
    if not any(b.legal_moves): continue
    expect={}
    for m in b.legal_moves:
        c=b.copy(); c.push(m)
        if c.is_checkmate(): expect[m.uci()]=('mate',1)
        elif rule_draw(c): expect[m.uci()]=('cp',0)
    if not expect: continue
    done+=1; lens.append(len(moves))
    res,best=e.scores("position startpos" if False else f"position fen r3k2r/pppppppp/1nb2bn1/8/8/1NB2BN1/PPPPPPPP/R3K2R w KQkq - 0 1 moves {' '.join(moves)}",4)
    if not res: fails.append(('noinfo',len(moves),best)); continue
    for mv,v in res[max(res)].items():
        if mv in expect:
            checked+=1
            if v[:2]!=expect[mv]: fails.append((len(moves),mv,v,expect[mv]))
print("games",done,"lengths",lens,"checked",checked,"fails",fails[:5])
