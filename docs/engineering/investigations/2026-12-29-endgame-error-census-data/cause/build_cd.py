import json, csv, sys, chess
sys.path.insert(0, '@WORK@/work/d/classify')
import exact
WT = '@WORK@/wt/d/'
inv = WT + 'docs/engineering/investigations/'
T, J, pos = [], [], []
pilot = {}
for l in open(inv + '2026-12-15-endgame-pilot-data/results.jsonl'):
    r = json.loads(l); pilot[r['id']] = r
for pid in ('mate-knbk', 'pawn-opposition', 'rook-philidor', 'rook-side-defence'):
    r = pilot[pid]; g = r['game']; moves = g['moves'][:-1]
    b = chess.Board(r['fen'])
    for u in moves: b.push_uci(u)
    before = 1 if r['goal'] == 'win' else 0
    a = exact.analyse(b, before)
    d = {'id': pid, 'start': r['fen'], 'moves': moves, 'fen': b.fen(), 'played': g['moves'][-1], 'before': before, **a}
    pos.append(d)
    for ev in ('classical', 'empyrean'):
        for n in (2000000, 20000000):
            T.append({'key': f'c|{pid}|{ev}|{n}', 'evaluator': ev, 'start': r['fen'], 'moves': moves, 'nodes': n})
        T.append({'key': f'c|{pid}|{ev}|played', 'evaluator': ev, 'start': r['fen'], 'moves': moves, 'nodes': 2000000, 'only': [d['played']]})
        T.append({'key': f'c|{pid}|{ev}|keep', 'evaluator': ev, 'start': r['fen'], 'moves': moves, 'nodes': 2000000, 'only': d['keep']})
    print(pid, b.fen(), 'keep', d['keep'], 'played', d['played'], 'dtz', d['dtz'])
ep = {r['id']: r for r in csv.DictReader(open(WT + 'tools/endgame-positions.csv'))}
for pid in ('mate-knbk', 'mate-kbbk', 'queen-knight-pawn', 'imbalance-saavedra'):
    for ev in ('classical', 'empyrean'):
        J.append({'key': f'd|{pid}|{ev}|2000000', 'evaluator': ev, 'fen': ep[pid]['fen'], 'nodes': 2000000, 'goal': 'win'})
for d in (('mates-60', '8/3p4/pp1B4/k7/p7/P1P5/2K5/4b3 w - - 0 1'), ('mirror-4', '4R3/8/8/1K3p2/5p2/2B5/2BNPp1R/4k1b1 w - - 0 1')):
    for ev in ('classical', 'empyrean'):
        for n in (1000000, 10000000):
            T.append({'key': f'd|{d[0]}|{ev}|{n}', 'evaluator': ev, 'start': d[1], 'moves': [], 'nodes': n})
rows = [json.loads(l) for l in open('q18/simple-develop-rules.jsonl')]
kbnk = sorted({(r['id'], r['fen']) for r in rows if r['family'] == 'KBNK'}, key=lambda x: int(x[0].split('-')[1]))
for i, f in kbnk:
    J.append({'key': f'kbnk|{i}|200000', 'evaluator': 'classical', 'fen': f, 'nodes': 200000, 'goal': 'win'})
open('c1.tasks.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in T))
J.sort(key=lambda j: j['nodes'])
open('p2.jobs.jsonl', 'w').write(''.join(json.dumps(t) + '\n' for t in J))
json.dump(pos, open('c.json', 'w'))
print(len(T), 'searches;', len(J), 'playouts;', len(kbnk), 'KBNK positions')
