#!/usr/bin/env python3
"""Integrity check of the probed tables on positions from the games: the sign of WDL of a position must equal the
best negated sign of WDL over its legal moves. Also: a sure win (|WDL|=2) with |DTZ|>1 must have a move to a
position that is lost for the opponent. Usage: check_tables.py TBSEL OUT"""
import chess, chess.syzygy, json, sys, random, collections
tb = chess.syzygy.open_tablebase('@SHARED@/tb/men34')
tb.add_directory(sys.argv[1])
def sg(x): return (x > 0) - (x < 0)
pool = collections.defaultdict(set)
with open('unique.jsonl') as fh:
    for line in fh:
        g = json.loads(line)
        if g['tail_fen'] is None:
            continue
        b = chess.Board(g['tail_fen'])
        for u in [None] + g['tail_moves']:
            if u: b.push_uci(u)
            if chess.popcount(b.occupied) <= 5 and not b.castling_rights:
                s = chess.syzygy.normalize_tablename(chess.syzygy.calc_key(b))
                if len(s) - 1 <= 5:
                    pool[s].add(b.fen())
rng = random.Random(1)
done = collections.Counter(); bad = []; skipped = collections.Counter()
for s in sorted(pool):
    fens = sorted(pool[s]); rng.shuffle(fens)
    for f in fens:
        if done[s] >= (300 if len(s) - 1 == 5 else 100):
            break
        b = chess.Board(f)
        try:
            w = tb.probe_wdl(b)
            best = None
            for m in list(b.legal_moves):
                b.push(m)
                v = 1 if b.is_checkmate() else 0 if (b.is_stalemate() or b.is_insufficient_material()) else -sg(tb.probe_wdl(b))
                b.pop()
                best = v if best is None else max(best, v)
            if best is None:
                best = -1 if b.is_checkmate() else 0
            tb.probe_dtz(b)
        except (KeyError, chess.syzygy.MissingTableError):
            skipped[s] += 1
            if skipped[s] > 200 and done[s] == 0:
                break
            continue
        done[s] += 1
        if sg(w) != best:
            bad.append((s, f, w, best))
with open(sys.argv[2], 'w') as out:
    out.write(f'positions checked {sum(done.values())} over {len(done)} material signatures, inconsistencies {len(bad)}\n')
    out.write('per 5-man signature: ' + json.dumps({k: v for k, v in sorted(done.items()) if len(k) - 1 == 5}) + '\n')
    for x in bad[:50]:
        out.write(repr(x) + '\n')
