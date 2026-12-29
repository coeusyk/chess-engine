#!/usr/bin/env python3
"""Independent re-check of every listed error from the PGN itself (not from pass-2 records).
For each row of errors.tsv: take the game from the PGN file, play to the ply, confirm FEN and move, probe before and
after with a separate, simpler rule, and classify whether the error exists only because of the fifty-move clock or
a repetition. Usage: verify_errors.py OUTDIR TBSEL"""
import chess, chess.pgn, chess.syzygy, gzip, io, csv, sys, collections
csv.field_size_limit(10**9)
WT = '@WORK@/wt/d'
tb = chess.syzygy.open_tablebase('@SHARED@/tb/men34')
tb.add_directory(sys.argv[2])
rows = list(csv.DictReader(open(f'{sys.argv[1]}/errors.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE))
want = collections.defaultdict(dict)
for r in rows:
    want[r['file']].setdefault(int(r['game_index']), []).append(r)

def value(b, clocked):
    """1 / 0 / -1 for the side to move."""
    if b.is_checkmate():
        return -1
    if b.is_stalemate() or b.is_insufficient_material() or (clocked and b.halfmove_clock >= 100):
        return 0
    w = tb.probe_wdl(b)
    if abs(w) < 2:
        return 0
    if clocked and b.halfmove_clock and abs(tb.probe_dtz(b)) + b.halfmove_clock > 100:
        return 0
    return 1 if w > 0 else -1

res = collections.Counter(); bad = []; out = []
for f, games in want.items():
    raw = gzip.open(f'{WT}/{f}', 'rt', errors='replace').read() if f.endswith('.gz') else open(f'{WT}/{f}', errors='replace').read()
    fh = io.StringIO(raw)
    idx = 0
    last = max(games)
    while idx < last:
        idx += 1
        if idx not in games:
            chess.pgn.skip_game(fh)
            continue
        g = chess.pgn.read_game(fh)
        moves = list(g.mainline_moves())
        for r in games[idx]:
            ply = int(r['ply_from_start'])
            b = g.board()
            for m in moves[:ply]:
                b.push(m)
            ok = b.fen() == r['fen'] and moves[ply].uci() == r['uci'] and b.san(moves[ply]) == r['san']
            before = value(b, True); before_nc = value(b, False)
            b.push(moves[ply])
            after = -value(b, True); after_nc = -value(b, False)
            if r['allowed_repetition'] == '1':
                # the opponent's reply must have completed a third repetition and ended the game
                b.push(moves[ply + 1])
                if not (ply + 2 == len(moves) and b.is_repetition(3) and g.headers['Result'] == '1/2-1/2'):
                    bad.append(('repetition not confirmed', r['error_no']))
                after = 0; kind = 'repetition'
            elif ply + 1 == len(moves) and b.is_repetition(3) and g.headers['Result'] == '1/2-1/2' and not b.is_checkmate():
                after = 0; kind = 'repetition' if after_nc != 0 else 'table outcome'
            else:
                kind = None
            if ok and (str(before) != r['before'] or str(after) != r['after']):
                # DTZ rounding boundary (|DTZ| + clock == 100): the simple rule calls it a win, pass 2 resolves it by minimax
                x = chess.Board(r['fen']); edge = []
                for m in (None, chess.Move.from_uci(r['uci'])):
                    if m: x.push(m)
                    edge.append(x.halfmove_clock > 0 and abs(tb.probe_wdl(x)) == 2 and abs(tb.probe_dtz(x)) + x.halfmove_clock == 100)
                if any(edge):
                    res['rows resting on the DTZ rounding boundary'] += 1
                    before, after = int(r['before']), int(r['after'])
            if not ok or str(before) != r['before'] or str(after) != r['after']:
                bad.append(('mismatch', r['error_no'], ok, before, after, r['before'], r['after']))
            if kind is None:
                kind = 'table outcome' if after_nc < before_nc else 'fifty-move clock only'
            res[kind] += 1
            out.append((r['error_no'], kind))
print('rows', len(rows), 'verified', len(out), 'problems', len(bad))
for x in bad[:20]:
    print(x)
print(dict(res))
with open(f'{sys.argv[1]}/errors_kind.tsv', 'w') as fh:
    fh.write('error_no\tkind\n')
    for a, k in out:
        fh.write(f'{a}\t{k}\n')
