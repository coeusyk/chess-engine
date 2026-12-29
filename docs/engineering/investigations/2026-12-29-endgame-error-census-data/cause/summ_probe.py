import json, glob, collections, sys
sys.path.insert(0, '.')
from load import results, verdict
a = {d['n']: d for d in json.load(open('a.json'))}
res = results('a1')
syz = {r['n']: r for r in json.load(open('syzygy_a.json'))}
P = [json.loads(l) for f in glob.glob('probe4_s*.jsonl') for l in open(f)]
print('interior-probe searches', len(P), 'with at least one probe', sum(p['probes'] > 0 for p in P))
for ev in ('classical', 'empyrean'):
    c = collections.Counter(); bycat = collections.defaultdict(collections.Counter)
    for p in P:
        _, n, e, _ = p['key'].split('|')
        if e != ev: continue
        d = a[int(n)]
        k0 = res[p['key']]['move'] in d['keep']; k1 = p['move'] in d['keep']
        c[(k0, k1)] += 1
        bycat[syz[int(n)]['t4']][(k0, k1)] += 1
    n = sum(c.values())
    print(f'{ev}: n={n}  keeps without tables {c[(True,True)]+c[(True,False)]}, with interior <=4 {c[(True,True)]+c[(False,True)]}; fixed {c[(False,True)]}, broken {c[(True,False)]}, still losing {c[(False,False)]}')
    for k, v in bycat.items():
        print('     ', k, 'n', sum(v.values()), 'fixed', v[(False, True)], 'broken', v[(True, False)], 'still losing', v[(False, False)])
