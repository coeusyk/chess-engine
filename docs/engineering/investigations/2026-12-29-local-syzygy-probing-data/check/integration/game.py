# usage: game.py SEED NGAMES NODES TABLES : engine plays both sides, table kept; claims checked against 5-man truth
import sys, os, random, chess, chess.syzygy, collections, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine, infos
W = '@WORK@/work/a-verify2'
S = '@SHARED@/tb'
seed, ng, nodes, tables = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
paths = ':'.join(S + '/' + t for t in tables.split(','))
tb = chess.syzygy.Tablebase(); tb.add_directory(S + '/men34'); tb.add_directory(S + '/men5')
def value(b):
    if b.is_checkmate(): return -1
    if b.halfmove_clock >= 100 or b.is_stalemate() or b.is_insufficient_material(): return 0
    w = tb.probe_wdl(b)
    if abs(w) != 2: return 0
    z = tb.probe_dtz(b)
    if abs(z) + b.halfmove_clock > 100: return 0
    return 1 if w > 0 else -1
rng = random.Random(seed)
rows = [l.split('|') for l in open(W + '/fz/five1.pos') if l.strip()]
cand = [r for r in rows if r[1] in ('2', '-2') and abs(int(r[2])) >= 5]
rng.shuffle(cand)
e = Engine(W + '/new.jar', ['setoption name SyzygyPath value ' + paths])
st = collections.Counter(); games = 0
for r in cand:
    if games >= ng: break
    start = chess.Board(r[0]); z = abs(int(r[2]))
    start.halfmove_clock = max(0, min(99, 100 - z - rng.choice([0, 0, 1, 2, 5, 20, 60])))
    if value(start) == 0: continue
    games += 1
    e.send('ucinewgame'); e.send('isready'); e.wait('readyok')
    b = chess.Board(start.fen()); moves = []
    first = value(b); first_turn = b.turn
    for ply in range(80):
        if b.is_checkmate() or b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock >= 100 or b.is_repetition(3): break
        lines = e.go('position fen ' + start.fen() + (' moves ' + ' '.join(moves) if moves else ''), 'go nodes ' + nodes)
        best = lines[-1].split()[1]
        try: v = value(b)
        except KeyError: break
        for d, k, sc, pv, raw in infos(lines):
            if (k == 'cp' and abs(sc) >= 99616) or k == 'mate':
                st['claims'] += 1
                if (sc > 0 and v != 1) or (sc < 0 and v != -1):
                    st['bad-' + k] += 1
                    if st['bad-' + k] <= 6: print('BAD', k, sc, 'truth', v, b.fen(), 'start', start.fen(), 'moves', ' '.join(moves), flush=True)
                    break
        mv = chess.Move.from_uci(best); b.push(mv); moves.append(best); st['plies'] += 1
        try: after = -value(b)
        except KeyError: break
        if after < v:
            st['dropped'] += 1
            if len(chess.SquareSet(b.occupied)) and st['dropped'] <= 8:
                b.pop(); print('DROP', b.fen(), best, v, after, 'pieces', chess.popcount(b.occupied), flush=True); b.push(mv)
    if b.is_checkmate(): out = '1-0' if not b.turn else '0-1'
    elif b.halfmove_clock >= 100: out = 'fifty'
    elif b.is_repetition(3): out = 'rep'
    elif b.is_stalemate(): out = 'stale'
    elif b.is_insufficient_material(): out = 'insuf'
    else: out = 'open'
    won = out in ('1-0', '0-1')
    st['games'] += 1; st['decided' if won else 'end-' + out] += 1
    if not won and st['end-' + out] <= 4: print('END', out, b.fen(), 'start', start.fen(), 'z', r[2], 'moves', len(moves))
e.close()
print(dict(st))
