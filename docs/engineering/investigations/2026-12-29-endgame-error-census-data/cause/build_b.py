"""Failure list (b): every failed game of Classical and Empyrean I in the 600 committed four-man games."""
import gzip, json, sys, chess, collections
sys.path.insert(0, '@WORK@/work/d/classify')
import exact
D = '@WORK@/wt/d/docs/engineering/investigations/2026-12-23-nnue-engine-responsibilities-data/four-men/'
rows = {l.split('\t')[0]: l.split('\t') for l in open(D + 'positions.tsv').read().splitlines()[1:]}
last = {}
for r in map(json.loads, gzip.open(D + 'run/games.jsonl.gz', 'rt')):
    last[r['id'], r['arm']] = r
out = []
for (i, arm), r in last.items():
    ev = {'classical': 'classical', 'empyrean-1': 'empyrean'}.get(arm)
    if ev is None:
        continue
    goal = rows[i][2]
    if r['result'] in ({'completed win'} if goal == 'win' else {'completed draw', 'preserved at the cap'}):
        continue
    kind = 'lost-draw' if goal == 'draw' else ('fifty-move' if r.get('after') == 'cursed-win' else 'blunder-to-draw')
    d = {'src': 'fourman', 'id': i, 'class': rows[i][1], 'evaluator': ev, 'goal': goal, 'kind': kind, 'start': rows[i][4], 'dtz_start': int(rows[i][3]),
         'game_moves': r['moves'], 'plies': r['plies'], 'men': 4}
    b = chess.Board(rows[i][4])
    moves = r['moves'][:-1]
    for u in moves:
        b.push_uci(u)
    before = 0 if goal == 'draw' else 1
    d['fail'] = {'moves': moves, 'fen': b.fen(), 'played': r['moves'][-1], 'clock': b.halfmove_clock, **exact.analyse(b, before)}
    if kind == 'fifty-move':   # the last move only makes it final: the position under test is the start position
        s = chess.Board(rows[i][4])
        d['root'] = {'moves': [], 'fen': s.fen(), **exact.analyse(s, 1)}
    out.append(d)
json.dump(out, open('b.json', 'w'))
print(len(out), collections.Counter((d['evaluator'], d['kind']) for d in out), collections.Counter((d['evaluator'], d['class']) for d in out))
