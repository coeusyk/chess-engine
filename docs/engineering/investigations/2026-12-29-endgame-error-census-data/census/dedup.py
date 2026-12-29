#!/usr/bin/env python3
"""Deduplicate pass-1 records by content and summarise the inventory. Writes unique.jsonl and dedup.txt."""
import json, glob, collections, sys
sys.path.insert(0, '@WORK@/work/d')
from runs import run_of
recs = []
for p in sorted(glob.glob('pass1/s*.jsonl')):
    with open(p) as fh:
        recs += [json.loads(l) for l in fh]
recs.sort(key=lambda r: (r['file'], r['idx']))
print('records parsed', len(recs))
errs = collections.Counter(r['file'] for r in recs if r['errors'])
print('records with PGN parse errors by file', dict(errs))
# test fixtures (movetext stripped or synthetic) are excluded, the two full games of pgn_pipeline are kept
fix = [r for r in recs if r['file'].startswith('tools/tests/fixtures/match_validation')]
print('excluded test fixture records (tools/tests/fixtures/match_validation)', len(fix),
      'with <=2 plies', sum(r['nplies'] <= 2 for r in fix))
recs = [r for r in recs if not r['file'].startswith('tools/tests/fixtures/match_validation')]
# canonical copy: prefer a segment file over the concatenated run file, so the order below is segments first
recs.sort(key=lambda r: (0 if '/segments/' in r['file'] else 1, r['file'], r['idx']))
seen = {}
uniq, dups = [], []
for r in recs:
    if r['key'] in seen:
        dups.append((r, seen[r['key']]))
    else:
        seen[r['key']] = r
        uniq.append(r)
print('after exclusion', len(recs), 'exact duplicates', len(dups), 'unique games', len(uniq))
c = collections.Counter((d[0]['file'].split('investigations/')[-1], d[1]['file'].split('investigations/')[-1]) for d in dups)
for k, v in c.most_common(20): print('  dup', v, k)
mk = collections.Counter(r['movekey'] for r in uniq)
print('unique games whose start position, moves and result equal another unique game (kept, different timing/comments):',
      sum(v - 1 for v in mk.values() if v > 1))
print('zero-move unique games', sum(r['nplies'] == 0 for r in uniq))
print('result *', sum(r['headers'].get('Result') == '*' for r in uniq))
sets = collections.OrderedDict()
for r in uniq:
    sets.setdefault(run_of(r['file'])[0], []).append(r)
print('\nset\tunique games\t*\treason counts')
for s, rs in sets.items():
    print(s, len(rs), sum(r['headers'].get('Result') == '*' for r in rs),
          dict(collections.Counter(r['reason'] for r in rs).most_common()), sep='\t')
with open('unique.jsonl', 'w') as out:
    for r in uniq:
        out.write(json.dumps(r) + '\n')
