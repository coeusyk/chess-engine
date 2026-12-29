import json, sys, collections
C='@WORK@/work/d/classify'
sys.path.insert(0,C)
import os; os.chdir(C)
from load import results, verdict
a={d['n']:d for d in json.load(open('a.json'))}
res=results('a1','a2','a3')
rows=json.load(open('a_rows.json'))
rho=json.load(open('rho.json'))
def cls(r):
    if r['v1']=='progress': return '1 notrepro'
    if r['v10']=='progress': return '2 search2M'
    if r['v30'] is None: return '3 fail2M nosearch6M'
    if r['v30']=='progress': return '4 only6M'
    e=r['rho'] is not None and r['rho']<0.1; k=r['need']>r['depth_best']
    return '5 eval+hor' if e and k else '5 eval' if e else '5 horizon' if k else '5 undet'
for lab,f in (('classical-own',lambda r:r['ev']=='classical' and r['own']),('empyrean-own',lambda r:r['ev']=='empyrean' and r['own']),('all classical search',lambda r:r['ev']=='classical')):
    S=[r for r in rows if f(r)]
    print('=====',lab,len(S))
    t=collections.defaultdict(collections.Counter)
    for r in S:
        c=cls(r)
        d=a[r['n']]
        last = 6000000 if r['v30'] is not None else 2000000 if r['v10'] is not None else 200000
        lastv = verdict(d,res[f"a|{r['n']}|{r['ev']}|{last}"]['move'])
        t[c][(r['kind'],lastv)]+=1
    for c in sorted(t): print(c, sum(t[c].values()), dict(t[c]))
    # criterion = keep only (the census error definition: outcome not worsened)
    def keeps(r,n):
        k=f"a|{r['n']}|{r['ev']}|{n}"
        if k not in res: return None
        return res[k]['move'] in a[r['n']]['keep']
    f1=[r for r in S if not keeps(r,200000)]
    f10=[r for r in f1 if keeps(r,2000000) is False]
    s30=[r for r in f10 if keeps(r,6000000) is not None]
    print('KEEP-ONLY criterion: keeps at 200k',len(S)-len(f1),'| 2M fixes',len(f1)-len(f10),'| fail 2M',len(f10),'| 6M sample',len(s30),'fixed',sum(keeps(r,6000000) for r in s30), 'fail', sum(not keeps(r,6000000) for r in s30))
    left=[r for r in s30 if not keeps(r,6000000)]
    c=collections.Counter()
    for r in left:
        e=r['rho'] is not None and r['rho']<0.1; k=r['need']>r['depth_best']
        c[('eval+hor' if e and k else 'eval' if e else 'horizon' if k else 'undet', r['kind'])]+=1
    print('  keep-only 6M-failing classes', sorted(c.items()))
