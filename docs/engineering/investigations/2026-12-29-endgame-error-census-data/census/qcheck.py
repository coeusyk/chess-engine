#!/usr/bin/env python3
"""Games that have a queen-against-rook or queen-against-pawn position at any point, and how they ended."""
import json, glob, collections
g = [json.loads(l) for l in open('unique.jsonl')]
p2 = {}
for f in glob.glob('pass2/s*.jsonl'):
    for l in open(f):
        r = json.loads(l)
        if 'tables5' not in r: p2[r['gi']] = r
hit = [i for i, r in p2.items() if any(k.split('|')[0] in ('KQvKR', 'KQvKP') for k in r['cls'])]
print('games with KQvKR or KQvKP and a move from it:', len(hit), 'of', len(g))
print('by result/ending:', dict(collections.Counter(g[i]['reason'] for i in hit)))
won = drew = 0
for i in hit:
    f = p2[i]['final']
    r = {'1-0': 1, '0-1': -1, '1/2-1/2': 0}.get(g[i]['headers']['Result'])
    if f['W'] is not None and r is not None and f['W'][0] != r:
        won += 1
    drew += r == 0
print('final exact outcome differs from recorded result:', won, ' drawn results:', drew)
print('errors with material KQvKR/KQvKP:', sum(e['sig'] in ('KQvKR', 'KQvKP') for r in p2.values() for e in r['errors']))
