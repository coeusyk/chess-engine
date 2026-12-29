"""run_search.py TASKS.jsonl SHARD NSHARDS OUT.jsonl   One search per task from an empty state (ucinewgame), with the game history.
Task: {key, evaluator, start, moves, nodes, only?}. One engine process per evaluator."""
import sys, json, time
sys.path.insert(0, '@WORK@/work/d/classify')
import vex
tasks = [json.loads(l) for l in open(sys.argv[1])]
shard, n, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
done = set()
try:
    done = {json.loads(l)['key'] for l in open(outp)}
except FileNotFoundError:
    pass
mine = [t for i, t in enumerate(tasks) if i % n == shard and t['key'] not in done]
engines = {}
with open(outp, 'a') as out:
    for t in mine:
        e = engines.get(t['evaluator'])
        if e is None:
            e = engines[t['evaluator']] = vex.Vex(t['evaluator'])
            e.search('8/8/4k3/6RK/2r3P1/8/8/8 b - - 5 73', nodes=300000, newgame=True)
        r = e.search(t['start'], t['moves'], t['nodes'], tuple(t.get('only', ())), newgame=True)
        r.pop('info', None)
        out.write(json.dumps({'key': t['key'], 'evaluator': t['evaluator'], 'nodes_limit': t['nodes'], **{k: v for k, v in r.items() if k != 'nodes'}, 'nodes_reported': r['nodes']}) + '\n')
        out.flush()
for e in engines.values():
    e.close()
