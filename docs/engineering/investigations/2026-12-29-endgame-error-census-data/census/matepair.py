#!/usr/bin/env python3
"""The two arms of the 2026-12-25 mate-verification campaign (same builds, time control and book, different seeds and
game counts): Classical run against Empyrean I run, per signature."""
import json, glob, collections
g = [json.loads(l) for l in open('unique.jsonl')]
mv = collections.defaultdict(collections.Counter); er = collections.defaultdict(collections.Counter); gm = collections.defaultdict(set); ge = collections.defaultdict(set)
for f in glob.glob('pass2/s*.jsonl'):
    for l in open(f):
        r = json.loads(l)
        if 'tables5' in r: continue
        x = g[r['gi']]['file']
        arm = 'Classical' if 'run-classical' in x else 'Empyrean I' if 'run-empyrean' in x else None
        if not arm: continue
        for k, v in r['cls'].items():
            s = k.split('|')[0]; mv[arm][s] += v; gm[(arm, s)].add(r['gi'])
        for e in r['errors']:
            er[arm][e['sig']] += 1; ge[(arm, e['sig'])].add(r['gi'])
print('signature\tarm\tchecked_moves\terrors\tgames_with_moves\tgames_with_errors')
for s in ('KRPvKR', 'KQPvKQ', 'KRvKN', 'KRvKB', 'KPvK', 'KPvKP', 'KRBvKR', 'KRNvKR'):
    for arm in ('Classical', 'Empyrean I'):
        print(s, arm, mv[arm][s], er[arm][s], len(gm[(arm, s)]), len(ge[(arm, s)]), sep='\t')
