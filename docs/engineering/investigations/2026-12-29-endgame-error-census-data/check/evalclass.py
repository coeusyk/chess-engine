import json, sys, collections, os
os.chdir('@WORK@/work/d/classify'); sys.path.insert(0,'.')
from load import results, verdict
a={d['n']:d for d in json.load(open('a.json'))}; res=results('a1','a2','a3'); rows=json.load(open('a_rows.json')); rho=json.load(open('rho.json'))
E={r['n']:r for r in rows if r['ev']=='classical' and r['own']}
def group(f): return [r for r in E.values() if f(r)]
fail6=group(lambda r:r['v1']!='progress' and r['v10']!='progress' and r['v30'] is not None and r['v30']!='progress')
ev=[r for r in fail6 if r['rho']<0.1 and r['need']<=r['depth_best']]
print('eval class', len(ev), collections.Counter((r['sig'],r['kind']) for r in ev))
def emp(S,n=200000):
    k=sum(res[f"a|{r['n']}|empyrean|{n}"]['move'] in a[r['n']]['keep'] for r in S); return f'{k}/{len(S)}'
print('Empyrean keeps at 200k on eval-class', emp(ev), ' on all 6M-failing', emp(fail6))
for s in ('KRPvKR','KQPvKQ','KRvKN','KRvKB'):
    S=group(lambda r:r['sig']==s)
    print(s,'rho classical',round(rho[s]['classical'],3),'empyrean',round(rho[s]['empyrean'],3),'| Classical keeps at 200k on Classical-made',sum(res[f"a|{r['n']}|classical|200000"]['move'] in a[r['n']]['keep'] for r in S),'Empyrean',emp(S))
# how much would random choice succeed
f1=group(lambda r:r['v1']!='progress'); 
def pfrac(S):
    v=[]
    for r in S:
        d=a[r['n']]; good=d['progress'] if d['before']==1 else d['keep']; v.append(len(good)/d['legal'])
    return sum(v)/len(v), sorted(v)[len(v)//2]
print('mean/median fraction of legal moves counting as success, over 200k failures', pfrac(f1), 'over all', pfrac(list(E.values())))
print('keep-fraction eval class', pfrac(ev))
# net success by budget
s1=sum(r['v1']=='progress' for r in E.values()); n=len(E)
s10_fail=sum(r['v10']=='progress' for r in f1)
samp=[r for r in E.values() if r['v1']=='progress' and r['v10'] is not None]; keepr=sum(r['v10']=='progress' for r in samp)/len(samp)
print('success 200k',s1/n,'est. 2M', (s10_fail+keepr*s1)/n, 'gross fixed', s10_fail, 'est. lost', (1-keepr)*s1)
# evaluation criterion under alternative: class rho irrelevant for drawn errors
print('6M-failing by kind', collections.Counter(r['kind'] for r in fail6), 'eval-class drawn', sum(r['kind']=='drawn' for r in ev))
print('eval-class won with keep-but-no-progress move at 6M', sum(res[f"a|{r['n']}|classical|6000000"]['move'] in a[r['n']]['keep'] for r in ev))
# drawn margins for eval class
ms=sorted(r['margin'] for r in ev if r['kind']=='drawn'); print('eval drawn margins median',ms[len(ms)//2],'within12',sum(abs(x)<=12 for x in ms),len(ms))
