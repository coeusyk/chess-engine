"""Men count at which the exact outcome was first lost, per game, census and extended replay."""
import json, glob, collections
W = '@WORK@/work/d'
for label, d in (('census, 26 five-man tables', W + '/pass2'), ('extended, 58 five-man tables', 'pass2_ext')):
    R = [json.loads(l) for f in glob.glob(d + '/s*.jsonl') for l in open(f)]
    E = [r for r in R if r.get('errors')]
    first = collections.Counter(min(r['errors'], key=lambda e: e['i'])['men'] for r in E)
    moves = collections.Counter(e['men'] for r in E for e in r['errors'])
    print(label, '| games with error', len(E), 'first loss at men', sorted(first.items()), '| error moves by men', sorted(moves.items()))
