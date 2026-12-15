import collections,json,math
rows=collections.defaultdict(dict)
for l in open(__import__('sys').argv[1]):
    r=json.loads(l)
    if r['ply']==6: rows[r['id']][r['state']]=r
S=('kept','history_cleared','both_cleared','tt_cleared','table_moves_only'); bad=lambda r:r['move']!=r['played']
def p(a,b): n=a+b; return 1.0 if not n else min(1.0,2*sum(math.comb(n,i) for i in range(min(a,b)+1))/2**n)
for kind in ('defend a draw','keep a win',''):
    R=[v for k,v in rows.items() if k.startswith(kind)]; print(kind or 'together',len(R),{s:sum(bad(v[s]) for v in R) for s in S})
for s in S[1:]:
    a=sum(bad(v['kept']) and not bad(v[s]) for v in rows.values()); b=sum(bad(v[s]) and not bad(v['kept']) for v in rows.values()); print('kept against',s,': only kept wrong',a,', only the other wrong',b,f', p {p(a,b):.3f}')
w=[v for v in rows.values() if any(bad(v[s]) for s in S)]; print('wrong in every state',sum(all(bad(v[s]) for s in S) for v in w),'of',len(w),'positions with any error')
