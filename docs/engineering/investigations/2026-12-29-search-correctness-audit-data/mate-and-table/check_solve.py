# independent AND-OR mate solver: fifty-move rule (clock>=100 and not mate = draw), python-chess rules
import chess, json, sys, time
class Lim(Exception): pass
def attacker(b,n,c):
    c[0]+=1
    if c[0]>c[1]: raise Lim
    moves=list(b.legal_moves)
    moves.sort(key=lambda m: not b.gives_check(m))
    for m in moves:
        if n==1 and not b.gives_check(m): continue
        if after(b,m,n,c): return True
    return False
def after(b,m,n,c):
    b.push(m)
    try:
        if b.is_checkmate(): return True
        if n==1 or b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock>=100: return False
        for r in list(b.legal_moves):
            b.push(r)
            try:
                if b.halfmove_clock>=100 or b.is_insufficient_material(): return False
                if not attacker(b,n-1,c): return False
            finally: b.pop()
        return True
    finally: b.pop()
res={'refuted':0,'true':0,'unresolved':0,'mated':0,'rootdrawn':0}
for f in sys.argv[1:]:
    for line in open(f):
        d=json.loads(line); r=d['rec']
        b=chess.Board(r['fen'])
        for mv in r['moves']: b.push_uci(mv)
        n=r['mate']
        if n<=0: res['mated']+=1; continue
        try:
            ok=after(b,chess.Move.from_uci(r['pv'][0]),n,[0,150000])
            res['true' if ok else 'refuted']+=1; print(n, ok, r['ev'], r['fen'], r['pv'][0], flush=True)
        except Lim: res['unresolved']+=1
print(res)
