# verify per line: the claim is about pv[0] (MultiPV / searchmoves)
import sys, json, chess
from collections import Counter
from verify import prove, board_of, pv_check
def main(outp, files, budget=1_000_000):
    recs=[]; ill=0
    for fn in files:
        for l in open(fn):
            r=json.loads(l)
            if r.get('ILLEGAL'): ill+=1; print('ILLEGAL/outside',r); continue
            recs.append(r)
    q=[]; idx=[]; res=[None]*len(recs); bad=Counter()
    for i,r in enumerate(recs):
        b=board_of(r); k=r['mate']
        if k==0: res[i]='true' if b.is_checkmate() else 'FALSE'; continue
        if not r['pv']: res[i]='nopv'; continue
        m=r['pv'][0]
        if k>0: q.append(('move',r['fen'],' '.join(r['moves']),m,str(k))); idx.append(i)
        else:
            c=b.copy(); c.push_uci(m)
            if c.is_game_over() : res[i]='FALSE(move ends game)'; continue
            q.append(('any',r['fen'],' '.join(r['moves']+[m]),'-',str(-k))); idx.append(i)
    ans=[]
    for s in range(0,len(q),300): ans+=prove(q[s:s+300],budget); print('batch',s+300,flush=True)
    for i,(p,ref,mk),qq in zip(idx,ans,q):
        k=int(qq[4])
        res[i]='true' if p else ('FALSE' if ref>=k else 'unresolved')
    print('claims',len(recs),Counter(res),'illegal',ill)
    pvb=Counter()
    with open(outp,'w') as f:
        for r,v in zip(recs,res):
            e=pv_check(r,board_of(r))
            if e: pvb[e.split(' at ')[0].split(' (')[0]]+=1
            if v!='true' or e: f.write(json.dumps(dict(verdict=v,pvproblem=e,rec=r))+'\n')
    print('pv problems',dict(pvb))
if __name__=='__main__':
    main(sys.argv[1], sys.argv[2:])
