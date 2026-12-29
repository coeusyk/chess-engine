"""Classes for the failed games of the four-man study (b). Inputs: b.json, b_rows.json, rho.json, rhot.json, p1_*.jsonl play-outs.
p4.jobs.jsonl = the failed wins not yet played at 2M; p5.jobs.jsonl = every Classical game still failing at 2M plus 4 KQvKR and
4 KQvKP Empyrean games still failing at 2M (random.Random(20261231), shuffled)."""
import json, glob, collections, csv, sys, chess
sys.path.insert(0, '.')
import exact
b = json.load(open('b.json')); R = json.load(open('b_rows.json')); rho = json.load(open('rho.json')); rhot = json.load(open('rhot.json'))
P = {r['key']: r for f in glob.glob('p1_*.jsonl') for r in map(json.loads, open(f))}
SIG = {'KQvKR': 'KQvKR', 'KQvKP': 'KQvKP', 'KRvKP': 'KRvKP', 'KBvKR': 'KRvKB', 'KNvKR': 'KRvKN'}
for r in R:
    d = b[r['k']]
    if d['kind'] == 'lost-draw':
        p = d['fail']; s = chess.Board(p['fen']); s.push_uci(p['played']); r['need'] = abs(exact.dtz(s))
    else:
        r['need'] = d['dtz_start']
    r['depth30'] = r['depth6000000']; r['rho'] = rho[SIG[r['class']]][r['ev']]; r['rhot'] = rhot[SIG[r['class']]][r['ev']]
    e1, e2, far = r['rho'] < 0.1, r['rhot'] < 0.1, r['need'] > r['depth30']
    name = lambda e: 'evaluation+horizon' if e and far else 'evaluation' if e else 'horizon (exact knowledge)' if far else 'undetermined'
    if d['kind'] == 'lost-draw':
        c = 'not reproduced' if r['v200000'] == 'progress' else 'search: 2M' if r['v2000000'] == 'progress' else '6M only' if r['v6000000'] == 'progress' else None
        r['cls'], r['cls2'] = (c, c) if c else (name(e1), name(e2))
    else:
        g = lambda n: (P.get(f"b|{r['k']}|{n}") or {}).get('result')
        r['play200k'], r['play2M'], r['play6M'] = g(200000), g(2000000), g(6000000)
        c = 'not reproduced' if r['play200k'] == 'completed win' else 'search: 2M' if r['play2M'] == 'completed win' else '6M only' if r['play6M'] == 'completed win' else None
        tail = '' if r['play6M'] else ' [no 6M game]'
        r['cls'], r['cls2'] = (c, c) if c else (name(e1) + tail, name(e2) + tail)
json.dump(R, open('b_rows.json', 'w'))
with open('fourman_classification.tsv', 'w') as f:
    w = csv.DictWriter(f, ['id', 'class', 'ev', 'kind', 'cls', 'cls2', 'dtz_start', 'need', 'depth30', 'play200k', 'play2M', 'play6M', 'v200000', 'v2000000', 'v6000000', 'margin', 's_keep', 's_played', 'rho', 'rhot', 'keep', 'legal'], delimiter='\t', extrasaction='ignore')
    w.writeheader(); w.writerows(R)
for ev in ('classical', 'empyrean'):
    for label, kinds in (('wins', ('fifty-move', 'blunder-to-draw')), ('draws', ('lost-draw',))):
        S = [r for r in R if r['ev'] == ev and r['kind'] in kinds]
        print(ev, label, len(S), 'primary', sorted(collections.Counter(r['cls'] for r in S).items()))
        print(ev, label, len(S), 'secondary', sorted(collections.Counter(r['cls2'] for r in S).items()))
    for kind in ('fifty-move', 'blunder-to-draw'):
        for n in ('play200k', 'play2M', 'play6M'):
            S = [r for r in R if r['ev'] == ev and r['kind'] == kind and r.get(n)]
            if S: print(ev, kind, n, f"converted {sum(r[n] == 'completed win' for r in S)}/{len(S)}")
    D = [r for r in R if r['ev'] == ev and r['kind'] == 'lost-draw']
    print(ev, 'draw margins: within 12 cp', sum(abs(r['margin']) <= 12 for r in D), 'within 50', sum(abs(r['margin']) <= 50 for r in D), 'played >= keeping', sum(r['margin'] <= 0 for r in D), 'of', len(D))
