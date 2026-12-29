"""Apply the fixed operational definitions to the census errors (a), per evaluator."""
import json, glob, collections, sys, csv, random
sys.path.insert(0, '.')
from load import results, verdict
a = [d for d in json.load(open('a.json')) if d['keep']]
res = results('a1', 'a2', 'a3', 'm2'); rho = json.load(open('rho.json')); rhot = json.load(open('rhot.json'))
syz = {r['n']: r for r in json.load(open('syzygy_a.json'))}
THR = 0.1
def val(r): return r['score'] if r['score_kind'] == 'cp' else (100000 - r['score'] if r['score'] > 0 else -100000 - r['score'])
recent_new = lambda d: ('722c336a' in d['engine'] or 'mate-verify' in d['engine'])
recent_08 = lambda d: any(s in d['engine'] for s in ('v0.8', '722c336a', 'mate-verify'))
rows = []
for ev in ('classical', 'empyrean'):
    for d in a:
        g = lambda n: res.get(f"a|{d['n']}|{ev}|{n}")
        r1, r10, r30 = g(200000), g(2000000), g(6000000)
        v1 = verdict(d, r1['move']); v10 = verdict(d, r10['move']) if r10 else None; v30 = verdict(d, r30['move']) if r30 else None
        kind = 'won' if d['before'] == 1 else 'drawn'
        need = abs(d['dtz']) if kind == 'won' else abs(syz[d['n']]['child_dtz'] or 0)
        best = r30 or r10 or r1
        row = {'n': d['n'], 'ev': ev, 'sig': d['sig'], 'kind': kind, 'v1': v1, 'v10': v10, 'v30': v30, 'own': d['evaluator'] == ev, 'orig': d['evaluator'],
               'recent_knowledge': recent_new(d), 'recent_08': recent_08(d), 'need': need, 'depth_best': best['depth'], 'seld_best': best['seldepth'],
               'rho': rho.get(d['sig'], {}).get(ev), 'rhot': rhot.get(d['sig'], {}).get(ev), 'keepfrac': len(d['keep']) / d['legal'], 'men': d['men'], 'changed': d['result_changed']}
        if kind == 'drawn':
            p, k = res[f"a|{d['n']}|{ev}|played"], res[f"a|{d['n']}|{ev}|keep"]
            row['margin'] = val(k) - val(p); row['s_keep'] = val(k); row['s_played'] = val(p)
        rows.append(row)
json.dump(rows, open('a_rows.json', 'w'))
def p(k, n): return f'{k} ({100 * k / n:.0f}%)' if n else '-'
for ev in ('classical', 'empyrean'):
    E = [r for r in rows if r['ev'] == ev]; n = len(E)
    print(f'\n===== {ev}: {n} errors ({sum(r["own"] for r in E)} made by this evaluator)')
    for label, sel in (('all', E), ('own evaluator only', [r for r in E if r['own']]), ('won, win->draw', [r for r in E if r['kind'] == 'won']), ('drawn, draw->loss', [r for r in E if r['kind'] == 'drawn']),
                       ('KRPvKR', [r for r in E if r['sig'] == 'KRPvKR']), ('not KRPvKR', [r for r in E if r['sig'] != 'KRPvKR']),
                       ('builds v0.8.0+', [r for r in E if r['recent_08']]), ('builds with KPK+bare-king rule', [r for r in E if r['recent_knowledge']])):
        m = len(sel)
        if not m: continue
        f1 = [r for r in sel if r['v1'] != 'progress']
        f10 = [r for r in f1 if r['v10'] != 'progress']
        s30 = [r for r in f10 if r['v30'] is not None]
        print(f'-- {label}: n={m} | not reproduced at 200k {p(m - len(f1), m)} | 2M fixes {p(len(f1) - len(f10), m)} | still failing at 2M {p(len(f10), m)}'
              + (f' | 30x sample {len(s30)}: fixed {p(sum(r["v30"] == "progress" for r in s30), len(s30))}' if s30 else ''))
    # the classes of the definitions, among 10x failures with a 30x search (all for Empyrean, a random 150 for Classical)
    f10 = [r for r in E if r['v1'] != 'progress' and r['v10'] != 'progress' and r['v30'] is not None]
    left = [r for r in f10 if r['v30'] != 'progress']
    for name, key in (('rho all random won positions', 'rho'), ('rho positions with DTZ>=11 (secondary)', 'rhot')):
        c = collections.Counter()
        for r in left:
            e = r[key] is not None and r[key] < THR
            k = r['need'] > r['depth_best']
            c['evaluation + horizon' if e and k else 'evaluation' if e else 'missing exact knowledge (horizon)' if k else 'undetermined (eval separates, horizon not exceeded)'] += 1
        print(f'   30x-failing n={len(left)} by {name}: {dict(c)}')
    print('   |DTZ| needed among 30x-failing:', sorted(collections.Counter('<=4' if r['need'] <= 4 else '5-12' if r['need'] <= 12 else '>12' for r in left).items()), 'median depth at 30x', sorted(r['depth_best'] for r in left)[len(left)//2], 'need > depth:', sum(r['need'] > r['depth_best'] for r in left), 'need > seldepth:', sum(r['need'] > r['seld_best'] for r in left))
    D = [r for r in E if r['kind'] == 'drawn']
    for label, sel in (('all drawn', D), ('drawn, failing at 200k', [r for r in D if r['v1'] != 'progress']), ('drawn, failing at 200k and 2M', [r for r in D if r['v1'] != 'progress' and r['v10'] != 'progress'])):
        ms = sorted(r['margin'] for r in sel); m = len(ms)
        print(f'   margin keep-minus-played (200k, each searched alone), {label}: n={m} median {ms[m//2]} quartiles {ms[m//4]}/{ms[3*m//4]} | within 12 cp {p(sum(abs(x) <= 12 for x in ms), m)} | within 50 {p(sum(abs(x) <= 50 for x in ms), m)} | losing move scored >= keeping {p(sum(x <= 0 for x in ms), m)} | keeping better by >100 {p(sum(x > 100 for x in ms), m)}')
# by signature
print()
for sig in ('KRPvKR', 'KQPvKQ', 'KRvKN', 'KRvKB', 'KPvK', 'KRNvKR', 'KRBvKR', 'KPvKP'):
    for ev in ('classical', 'empyrean'):
        S = [r for r in rows if r['ev'] == ev and r['sig'] == sig]
        f1 = [r for r in S if r['v1'] != 'progress']; f10 = [r for r in f1 if r['v10'] != 'progress']; s30 = [r for r in f10 if r['v30'] is not None]
        print(f'{sig:8s} {ev:9s} n={len(S):4d} not-reproduced {len(S)-len(f1):4d} 2M-fixes {len(f1)-len(f10):4d} still {len(f10):4d} | 30x sample {len(s30):3d} fixed {sum(r["v30"]=="progress" for r in s30):3d} | rho all {S[0]["rho"]:+.3f} tech {S[0]["rhot"] if S[0]["rhot"] is None else round(S[0]["rhot"],3)}')
