import json
a = json.load(open('a.json')); b = json.load(open('b.json'))
T = []
def add(key, ev, start, moves, nodes, only=None):
    t = {'key': key, 'evaluator': ev, 'start': start, 'moves': moves, 'nodes': nodes}
    if only: t['only'] = only
    T.append(t)
for k, d in enumerate(b):
    ev = d['evaluator']
    p = d['root'] if d['kind'] == 'fifty-move' else d['fail']
    for n in (200000, 2000000, 6000000):
        add(f"b|{k}|{ev}|{n}", ev, d['start'], p['moves'], n)
    if d['kind'] != 'fifty-move':
        add(f"b|{k}|{ev}|played", ev, d['start'], p['moves'], 200000, [p['played']])
        add(f"b|{k}|{ev}|keep", ev, d['start'], p['moves'], 200000, p['keep'])
open('b1.tasks.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in T)); print('b1', len(T))
T = []
for d in a:
    if not d['keep']:
        continue
    for ev in ('classical', 'empyrean'):
        add(f"a|{d['n']}|{ev}|played", ev, d['start'], d['moves'], 200000, [d['played']])
        add(f"a|{d['n']}|{ev}|keep", ev, d['start'], d['moves'], 200000, d['keep'])
open('m.tasks.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in T)); print('m', len(T))
P = []
for k, d in enumerate(b):
    if d['kind'] in ('fifty-move', 'blunder-to-draw'):
        for n in (200000, 2000000):
            P.append({'key': f"b|{k}|{n}", 'evaluator': d['evaluator'], 'fen': d['start'], 'nodes': n, 'goal': 'win'})
P.sort(key=lambda t: t['nodes'])
open('p1.jobs.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in P)); print('p1', len(P))
