import json, sys, collections
sys.path.insert(0, '.')
from load import results, verdict
a = json.load(open('a.json')); res = results('a1', 'a2', 'a3') 
for ev in ('classical', 'empyrean'):
    t = collections.Counter(); samp = collections.Counter()
    for d in a:
        if not d['keep']: continue
        v1 = verdict(d, res[f"a|{d['n']}|{ev}|200000"]['move'])
        r10 = res.get(f"a|{d['n']}|{ev}|2000000")
        kind = 'win' if d['before'] == 1 else 'draw'
        if v1 == 'progress':
            if r10: samp[(kind, verdict(d, r10['move']))] += 1
        else:
            t[(kind, v1, verdict(d, r10['move']) if r10 else None)] += 1
    print(ev, '1x-failing -> 10x', sorted(t.items()))
    print(ev, '1x-success sample -> 10x', sorted(samp.items()))
