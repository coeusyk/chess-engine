"""Which measured failures would local Syzygy up to N men remove? Census errors (a) and four-man study failures (b)."""
import json, sys, csv, chess, collections
sys.path.insert(0, '@WORK@/work/d/classify')
import exact
a = json.load(open('a.json'))
out = []
for d in a:
    b = chess.Board(d['fen']); m = chess.Move.from_uci(d['played'])
    cap = b.is_capture(m); b.push(m)
    r = {'n': d['n'], 'men': d['men'], 'capture': cap, 'child_men': chess.popcount(b.occupied), 'before': d['before'], 'game': d['file'] + '#' + str(d['idx']), 'ply': d['ply'], 'result_changed': d['result_changed'], 'engine': d['engine']}
    r['child_dtz'] = exact.dtz(b)
    if d['men'] == 5:
        if cap:
            r['t4'] = 'played move is the capture into the 4-man ending'
        else:
            hit = False
            need = 0 if d['before'] == 1 else 1     # value the opponent's reply has to reach (their view): a draw, or a win
            for c in list(b.legal_moves):
                if not b.is_capture(c):
                    continue
                b.push(c); o = exact.outcome(b); b.pop()
                if o[2] != 'missing' and -o[1] >= need:
                    hit = True; break
            r['t4'] = "opponent's refutation starts with a capture into the 4-man ending" if hit else 'quiet refutation, no immediate capture'
    out.append(r)
json.dump(out, open('syzygy_a.json', 'w'))
def pct(k, n): return f'{k} ({100*k/n:.1f}%)'
n = len(out)
print('census errors', n)
print('by men before the move', sorted(collections.Counter(r['men'] for r in out).items()))
c = collections.Counter()
for r in out:
    if r['men'] <= 4: c['root probing, <=4-man tables'] += 1
    else: c['5 men: ' + r['t4']] += 1
for k, v in sorted(c.items()): print('  ', k, pct(v, n))
q = [r for r in out if r.get('t4', '').startswith('quiet')]
print('quiet 5-man errors: |DTZ| of the position after the error (plies to the next capture or pawn move for the refuting side)',
      sorted(collections.Counter('<=4' if abs(r['child_dtz'] or 0) <= 4 else '5-10' if abs(r['child_dtz']) <= 10 else '11-20' if abs(r['child_dtz']) <= 20 else '>20' for r in q).items()))
for label, sel in (('all errors', out), ('errors that changed the recorded result', [r for r in out if r['result_changed'].startswith('yes')])):
    print(label, len(sel), {f'root<={N}': pct(sum(r['men'] <= N for r in sel), len(sel)) for N in (3, 4, 5)},
          'plus interior<=4 (capture cases)', pct(sum(r['men'] <= 4 or r['t4'][0] in 'po' for r in sel), len(sel)))
first = {}
for r in sorted(out, key=lambda r: r['ply']):
    first.setdefault(r['game'], r)
print('games with a measured error', len(first), 'men at the first measured loss of the exact outcome', sorted(collections.Counter(r['men'] for r in first.values()).items()))
fr = {}
for r in sorted(out, key=lambda r: r['ply']):
    if r['result_changed'].startswith('yes'): fr.setdefault(r['game'], r)
print('games with a result-changing error', len(fr), 'men at the first result-changing error', sorted(collections.Counter(r['men'] for r in fr.values()).items()))
e = [r for r in out if 'Empyrean' in r['engine']]
print('Empyrean I errors', len(e), sorted(collections.Counter(r['men'] for r in e).items()), sorted(collections.Counter(r.get('t4') for r in e).items(), key=str))
