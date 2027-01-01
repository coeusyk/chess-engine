"""Captures from a 6-man position into a 5-man table position, all unique committed games: a lower bound on errors there,
proven when another capture from the same position reaches a better exact value for the mover."""
import json, sys, chess, collections
sys.path.insert(0, '@WORK@/work/d/classify')
import exact
c = collections.Counter(); ex = []
shard, ns = int(sys.argv[1]), int(sys.argv[2])
for gi, line in enumerate(open('@WORK@/work/d/unique.jsonl')):
    if gi % ns != shard:
        continue
    g = json.loads(line)
    if g['tail_fen'] is None:
        continue
    b = chess.Board(g['tail_fen'])
    for i, u in enumerate(g['tail_moves']):
        m = chess.Move.from_uci(u)
        if chess.popcount(b.occupied) == 6 and b.is_capture(m) and not b.castling_rights:
            b.push(m); o = exact.outcome(b); b.pop()
            if o[2] == 'missing':
                c['capture into a missing table'] += 1
            else:
                c['captures judged'] += 1
                v = -o[1]                      # best case for the mover
                others = []
                for x in b.legal_moves:
                    if x != m and b.is_capture(x):
                        b.push(x); p = exact.outcome(b); b.pop()
                        if p[2] != 'missing':
                            others.append(-p[1])   # guaranteed value for the mover
                c[f'value for the mover after the capture {o[0] if o[0]==o[1] else "?"}'] += 1
                if others and max(others) > -o[0]:
                    c['proven error (a better capture existed)'] += 1
                    ex.append([g['file'], g['idx'], b.fen(), u, -o[0], max(others), g['headers']])
        b.push(m)
    c['games'] += 1
json.dump([dict(c), ex], open(f'trans6_s{shard}.json', 'w'))
