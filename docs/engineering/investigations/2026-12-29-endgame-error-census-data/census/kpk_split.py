#!/usr/bin/env python3
"""KPvK errors split by whether the mover's build contains the KPK bitbase (engine-core Kpk.java: present in
722c336a, 71519539, v0.9.0 and develop 7b347c2b, absent in every older build of the corpus)."""
import json, glob, collections, sys
sys.path.insert(0, '@WORK@/work/d')
from runs import identity
g = [json.loads(l) for l in open('unique.jsonl')]
mv = collections.Counter(); er = collections.Counter()
for f in glob.glob('pass2/s*.jsonl'):
    for l in open(f):
        r = json.loads(l)
        if 'tables5' in r: continue
        x = g[r['gi']]
        def has(w):
            i = identity(x['file'], x['headers']['White' if w else 'Black'])
            return 'with Kpk' if ('722c336a' in i or '71519539' in i) else 'without Kpk'
        for k, v in r['cls'].items():
            s, b, w = k.split('|')
            if s == 'KPvK': mv[has(int(w))] += v
        for e in r['errors']:
            if e['sig'] == 'KPvK': er[has(e['mover_white'])] += 1
print('KPvK checked moves', dict(mv), 'errors', dict(er))
