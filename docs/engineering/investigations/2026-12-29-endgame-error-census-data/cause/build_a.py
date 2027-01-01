"""Failure list (a): the 1,208 census errors with history, keeping set and progress set."""
import json, sys, csv, chess, glob, collections
sys.path.insert(0, '@WORK@/work/d/classify')
import exact
W = '@WORK@/work/d'
rows = list(csv.DictReader(open(W + '/out/errors.tsv'), delimiter='\t'))
games = [json.loads(l) for l in open(W + '/unique.jsonl')]
byfile = {(g['file'], g['idx']): g for g in games}
out = []
for r in rows:
    g = byfile[(r['file'], int(r['game_index']))]
    i = int(r['ply_from_start']) - g['tail_start']
    moves = g['tail_moves'][:i]
    b = chess.Board(g['tail_fen'])
    for u in moves:
        b.push_uci(u)
    assert b.fen() == r['fen'], (r['error_no'], b.fen(), r['fen'])
    assert g['tail_moves'][i] == r['uci']
    before = int(r['before'])
    a = exact.analyse(b, before)
    assert r['uci'] not in a['keep'], (r['error_no'], 'played move in keep set')
    ev = 'empyrean' if 'Empyrean' in r['mover_engine'] else ('classical' if 'Classical' in r['mover_engine'] else 'other')
    d = {'src': 'census', 'n': int(r['error_no']), 'game': r['game_id'], 'file': r['file'], 'idx': int(r['game_index']), 'ply': int(r['ply_from_start']),
         'start': g['tail_fen'], 'moves': moves, 'fen': r['fen'], 'played': r['uci'], 'sig': r['material'], 'men': int(r['men']), 'clock': int(r['halfmove_clock']),
         'before': before, 'after': int(r['after']), 'evaluator': ev, 'engine': r['mover_engine'], 'set': r['set'], 'result_changed': r['result_changed'],
         'comment': r['mover_comment'], **a}
    out.append(d)
json.dump(out, open('a.json', 'w'))
print(len(out), 'tables5 available', len(exact.TABLES5))
print('types', collections.Counter((d['before'], d['after']) for d in out))
print('keep/legal median', sorted(len(d['keep']) / d['legal'] for d in out)[len(out)//2])
print('unknown children', sum(bool(d['unknown']) for d in out))
print('empty keep', sum(not d['keep'] for d in out), 'won with no progress move', sum(d['before'] == 1 and not d['progress'] for d in out))
