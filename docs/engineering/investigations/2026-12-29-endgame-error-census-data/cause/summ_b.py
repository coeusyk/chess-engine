import json, glob, collections, sys
sys.path.insert(0, '.')
from load import results, verdict
b = json.load(open('b.json')); res = results('b1'); rho = json.load(open('rho.json')); rhot = json.load(open('rhot.json'))
play = {}
for f in glob.glob('p1_*.jsonl'):
    for l in open(f):
        r = json.loads(l); play[r['key']] = r
def val(r): return r['score'] if r['score_kind'] == 'cp' else (100000 - r['score'] if r['score'] > 0 else -100000 - r['score'])
rows = []
for k, d in enumerate(b):
    ev = d['evaluator']; p = d['root'] if d['kind'] == 'fifty-move' else d['fail']
    r = {'k': k, 'id': d['id'], 'class': d['class'], 'ev': ev, 'kind': d['kind'], 'dtz_start': d['dtz_start'], 'keep': len(p['keep']), 'legal': p['legal']}
    for n in (200000, 2000000, 6000000):
        x = res[f"b|{k}|{ev}|{n}"]; pp = dict(p, before=0 if d['goal'] == 'draw' else 1)
        r[f'v{n}'] = verdict(pp, x['move']); r[f'depth{n}'] = x['depth']; r[f'seld{n}'] = x['seldepth']
    if d['kind'] != 'fifty-move':
        a, c = res[f"b|{k}|{ev}|played"], res[f"b|{k}|{ev}|keep"]
        r['margin'] = val(c) - val(a); r['s_played'] = val(a); r['s_keep'] = val(c); r['fail_dtz_after'] = None
    for n in (200000, 2000000):
        g = play.get(f'b|{k}|{n}')
        if g: r[f'play{n}'] = 'converted' if g['result'] == 'completed win' else (g.get('after') or g.get('ending'))
    rows.append(r)
json.dump(rows, open('b_rows.json', 'w'))
for ev in ('classical', 'empyrean'):
    E = [r for r in rows if r['ev'] == ev]
    print('==', ev, len(E), collections.Counter(r['kind'] for r in E))
    for kind in ('fifty-move', 'blunder-to-draw', 'lost-draw'):
        S = [r for r in E if r['kind'] == kind]
        if not S: continue
        print(f'  {kind} n={len(S)}: position test keep+progress at 200k/2M/6M:',
              [sum(r[f"v{n}"] == 'progress' for r in S) for n in (200000, 2000000, 6000000)],
              'keep-no-progress:', [sum(r[f"v{n}"] == 'keep' for r in S) for n in (200000, 2000000, 6000000)],
              'median depth', [sorted(r[f"depth{n}"] for r in S)[len(S)//2] for n in (200000, 2000000, 6000000)],
              'median |G|/legal', round(sorted(r['keep']/r['legal'] for r in S)[len(S)//2], 2))
        for cls in sorted({r['class'] for r in S}):
            C = [r for r in S if r['class'] == cls]
            print(f'      {cls}: n={len(C)} 200k {sum(r["v200000"]=="progress" for r in C)} 2M {sum(r["v2000000"]=="progress" for r in C)} 6M {sum(r["v6000000"]=="progress" for r in C)}',
                  'dtz', sorted(r['dtz_start'] for r in C), 'rho all', round(rho[cls][ev], 3) if cls in rho else None, 'rho dtz>=11', round(rhot[cls][ev], 3) if cls in rhot else None)
        if kind == 'fifty-move':
            for n in (200000, 2000000):
                P = [r for r in S if f'play{n}' in r]
                print(f'    play-out at {n}: n={len(P)}', collections.Counter(r[f'play{n}'] for r in P), {c: f"{sum(r[f'play{n}']=='converted' for r in P if r['class']==c)}/{sum(r['class']==c for r in P)}" for c in sorted({r['class'] for r in P})})
        if kind != 'fifty-move':
            m = sorted(r['margin'] for r in S)
            print('    margin keep - played (cp) at 200k: sorted', m, 'within 12:', sum(abs(x) <= 12 for x in m), 'within 50:', sum(abs(x) <= 50 for x in m), 'played >= keep:', sum(x <= 0 for x in m))
    P = [r for r in E if r['kind'] == 'blunder-to-draw']
    if P: print('    blunder-to-draw play-outs', [(r['id'], r.get('play200000'), r.get('play2000000')) for r in P])
