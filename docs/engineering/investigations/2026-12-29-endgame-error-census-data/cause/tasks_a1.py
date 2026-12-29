import json
a = json.load(open('a.json'))
with open('a1.tasks.jsonl', 'w') as f:
    for ev in ('classical', 'empyrean'):
        for d in a:
            f.write(json.dumps({'key': f"a|{d['n']}|{ev}|200000", 'evaluator': ev, 'start': d['start'], 'moves': d['moves'], 'nodes': 200000}) + '\n')
