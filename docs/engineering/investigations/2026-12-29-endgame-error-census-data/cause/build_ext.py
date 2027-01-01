"""Errors that only the newly present tables show (pass2_ext minus the census), with keep and progress sets and search tasks."""
import json, glob, sys, chess, collections
sys.path.insert(0, '@WORK@/work/d/classify')
import exact
W = '@WORK@/work/d'
games = [json.loads(l) for l in open(W + '/unique.jsonl')]
def load(d):
    return {(r['gi'], e['i']): e for f in glob.glob(d + '/s*.jsonl') for l in open(f) for r in [json.loads(l)] if 'gi' in r for e in r['errors']}
old, new = load(W + '/pass2'), load('pass2_ext')
print('census errors also found now', len(set(old) & set(new)), 'of', len(old), '| new', len(set(new) - set(old)))
out, T = [], []
for k, (gi, i) in enumerate(sorted(set(new) - set(old))):
    g = games[gi]; e = new[gi, i]; moves = g['tail_moves'][:i]
    b = chess.Board(g['tail_fen'])
    for u in moves: b.push_uci(u)
    assert b.fen() == e['fen']
    before = e['before'][0]
    a = exact.analyse(b, before)
    out.append({'n': f'x{k}', 'sig': e['sig'], 'men': e['men'], 'before': before, 'start': g['tail_fen'], 'moves': moves, 'fen': e['fen'], 'played': e['uci'], **a})
    if a['keep']:
        for ev in ('classical', 'empyrean'):
            T.append({'key': f'x|{k}|{ev}|200000', 'evaluator': ev, 'start': g['tail_fen'], 'moves': moves, 'nodes': 200000})
json.dump(out, open('x.json', 'w'))
open('x1.tasks.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in T)); print(len(out), 'errors', len(T), 'searches', collections.Counter(d['sig'] for d in out))
