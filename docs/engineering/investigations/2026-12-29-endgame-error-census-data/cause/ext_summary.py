"""Summary of the census replay with every 5-man table present now (pass2_ext), against the 26-table census."""
import json, glob, collections, sys
W = '@WORK@/work/d'
games = [json.loads(l) for l in open(W + '/unique.jsonl')]
def load(d):
    out = {}
    for f in glob.glob(d + '/s*.jsonl'):
        for l in open(f):
            r = json.loads(l)
            if 'gi' in r: out[r['gi']] = r
    return out
RES = {'1-0': 1, '0-1': -1, '1/2-1/2': 0}
for label, d in (('26-table census (pass2)', W + '/pass2'), (f'{len(glob.glob("tbsel_ext/*.rtbw"))} 5-man tables (pass2_ext)', 'pass2_ext')):
    R = load(d)
    errs = [(gi, e) for gi, r in R.items() for e in r['errors']]
    checked = collections.Counter(); missing = collections.Counter()
    for r in R.values():
        checked.update(r['checked']); missing.update(r['missing'])
    completed = [gi for gi in R if games[gi]['headers'].get('Result') in RES] if isinstance(games[0]['headers'], dict) else None
    print('==', label)
    print(' checked moves', dict(checked), 'total', sum(checked.values()), 'unchecked', sum(missing.values()), 'errors', len(errs), 'games with error', len({g for g, _ in errs}))
    print(' errors by signature', collections.Counter(e['sig'] for _, e in errs).most_common(14))
    for key in ('entry', 'entry4'):
        c = collections.Counter()
        for gi, r in R.items():
            e, f = r[key], r['final']
            h = games[gi]['headers']; h = h if isinstance(h, dict) else eval(h)
            res = RES.get(h.get('Result'))
            if not e or res is None or e['W'] is None or e['W'][0] != e['W'][1]: continue
            c['known'] += 1
            if res == e['W'][0]: c['result equals entry value'] += 1
            elif f and f['W'] is not None and f['W'][0] == f['W'][1] == e['W'][0]: c['differs: adjudication'] += 1
            else: c['differs: play'] += 1
        print(f' at {key}:', dict(c))
