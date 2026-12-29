"""Classes for the errors that only the newly present tables show (supplement to the census)."""
import json, sys, collections, chess
sys.path.insert(0, '.')
from load import results, verdict
import exact
x = json.load(open('x.json')); res = results('x1', 'x2', 'x3'); rho = json.load(open('rhox.json')); rho.update({k: v for k, v in json.load(open('rho.json')).items() if k not in rho})
rows = []
for k, d in enumerate(x):
    if not d['keep']: continue
    if d['before'] == 1:
        need = abs(d['dtz'])
    else:
        b = chess.Board(d['fen']); b.push_uci(d['played'])
        try: need = abs(exact.dtz(b))
        except Exception: need = None
    for ev in ('classical', 'empyrean'):
        r = [res.get(f'x|{k}|{ev}|{n}') for n in (200000, 2000000, 6000000)]
        v = [verdict(d, t['move']) if t else None for t in r]
        best = r[2] or r[1] or r[0]
        rh = rho.get(d['sig'], {}).get(ev)
        if v[0] == 'progress': c = 'not reproduced at 200k'
        elif v[1] == 'progress': c = 'search: fixed at 2M'
        elif v[2] == 'progress': c = 'fixed only at 6M'
        else:
            e = rh is not None and rh < 0.1; h = need is not None and need > best['depth']
            c = 'evaluation+horizon' if e and h else 'evaluation' if e else 'horizon' if h else 'undetermined'
        rows.append({'n': d['n'], 'ev': ev, 'sig': d['sig'], 'kind': 'won' if d['before'] == 1 else 'drawn', 'class': c, 'need': need})
json.dump(rows, open('x_rows.json', 'w'))
for ev in ('classical', 'empyrean'):
    S = [r for r in rows if r['ev'] == ev]
    print(ev, len(S), dict(collections.Counter(r['class'] for r in S)))
