import json, random, sys
sys.path.insert(0, '.')
from load import results, verdict
a = json.load(open('a.json')); res = results('a1', 'a2')
rng = random.Random(20261229); out = []
for ev, k in (('classical', 150), ('empyrean', 1000)):
    fail = [d for d in a if d['keep'] and verdict(d, res[f"a|{d['n']}|{ev}|200000"]['move']) != 'progress'
            and verdict(d, res[f"a|{d['n']}|{ev}|2000000"]['move']) != 'progress']
    pick = rng.sample(fail, min(k, len(fail)))
    print(ev, 'failing at 1x and 10x', len(fail), 'sampled for 30x', len(pick))
    out += [{'key': f"a|{d['n']}|{ev}|6000000", 'evaluator': ev, 'start': d['start'], 'moves': d['moves'], 'nodes': 6000000} for d in pick]
rng.shuffle(out)
open('a3.tasks.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in out))
by = {d['n']: d for d in a}
m = [json.loads(l) for l in open('m.tasks.jsonl')]
m = [t for t in m if by[int(t['key'].split('|')[1])]['before'] == 0]
open('m2.tasks.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in m)); print('margin tasks (draws)', len(m))
