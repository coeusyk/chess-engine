#!/usr/bin/env python3
"""Resignation adjudications of positions the tables call drawn: scores both engines reported at the end, by
material, and by evaluator of the resigning side. Output also lists every such game."""
import json, glob, collections, re, statistics, sys
sys.path.insert(0, '@WORK@/work/d')
from runs import run_of, identity
g = [json.loads(l) for l in open('unique.jsonl')]
p2 = {}
for f in glob.glob('pass2/s*.jsonl'):
    for l in open(f):
        r = json.loads(l)
        if 'tables5' not in r: p2[r['gi']] = r
def score(c):
    m = re.match(r'\s*([+-]?)(M?)(\d+(?:\.\d+)?)/', c or '')
    if not m: return None
    v = 100.0 if m.group(2) else float(m.group(3))
    return -v if m.group(1) == '-' else v
rows = []
tot_resign = collections.Counter()
for i, x in enumerate(g):
    r = p2.get(i)
    res = x['headers']['Result']
    if not r or x['reason'] not in ('White wins by adjudication', 'Black wins by adjudication'):
        continue
    f = r['final']
    loser = 'Black' if res == '1-0' else 'White'
    lid = identity(x['file'], x['headers'][loser])
    ev = 'Empyrean I' if 'Empyrean' in lid else 'Classical'
    if f['W'] is None:
        continue
    tot_resign[ev] += 1
    if f['W'][0] != 0:
        continue
    cs = x['tail_comments']
    # the side that moved last
    import chess
    last_mover_white = not chess.Board(x['end']['fen']).turn
    loser_white = loser == 'White'
    ls = score(cs[-1] if last_mover_white == loser_white else cs[-2])
    ws = score(cs[-2] if last_mover_white == loser_white else cs[-1])
    rows.append((x['file'].replace('docs/engineering/investigations/', '').replace('.pgn.gz', '').replace('.pgn', '') + '#' + str(x['idx']),
                 f['sig'], res, ev, ls, ws, f['fen']))
with open('out/wrong_resignations.tsv', 'w') as fh:
    fh.write('game\tfinal_signature\tresult\tresigning_evaluator\tresigning_side_last_score\twinning_side_last_score\tfinal_fen\n')
    for t in rows:
        fh.write('\t'.join(str(v) for v in t) + '\n')
print('drawn positions awarded by resignation:', len(rows), 'of resignations with a probeable final position', dict(tot_resign))
print('by evaluator of the resigning side', dict(collections.Counter(t[3] for t in rows)))
for s, n in collections.Counter(t[1] for t in rows).most_common(8):
    sub = [t for t in rows if t[1] == s]
    ls = [t[4] for t in sub if t[4] is not None]; ws = [t[5] for t in sub if t[5] is not None]
    print(s, n, 'median last score of resigning side', statistics.median(ls) if ls else None, 'of winning side', statistics.median(ws) if ws else None,
          'both sides beyond 4 pawns', sum(1 for t in sub if t[4] is not None and t[5] is not None and t[4] <= -4 and t[5] >= 4))
