import json, random, sys
sys.path.insert(0, '.')
from load import results, verdict
a = json.load(open('a.json')); res = results('a1')
rng = random.Random(20261228)
out, succ = [], {'classical': [], 'empyrean': []}
for ev in ('classical', 'empyrean'):
    for d in a:
        if not d['keep']:
            continue
        v = verdict(d, res[f"a|{d['n']}|{ev}|200000"]['move'])
        t = {'key': f"a|{d['n']}|{ev}|2000000", 'evaluator': ev, 'start': d['start'], 'moves': d['moves'], 'nodes': 2000000}
        (out if v != 'progress' else succ[ev]).append(t)
    out += rng.sample(succ[ev], 150)
rng.shuffle(out)
open('a2.tasks.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in out))
print(len(out))
