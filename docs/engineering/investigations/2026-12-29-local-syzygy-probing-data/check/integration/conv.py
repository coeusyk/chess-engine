# usage: conv.py SEED NGAMES NODES JAR TABLES|none [rootpieces] : engine plays the winner of a won 5-man root, DTZ-best defence
import sys, os, random, chess, chess.syzygy, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine, infos
W = '@WORK@/work/a-verify2'
S = '@SHARED@/tb'
seed, ng, nodes, jar, tables = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
tb = chess.syzygy.Tablebase(); tb.add_directory(S + '/men34'); tb.add_directory(S + '/men5')
rng = random.Random(seed)
rows = [l.split('|') for l in open(W + '/fz/five1.pos') if l.strip()]
more = [l.split('|') for l in open(W + '/fz/conv.pos') if l.strip()] if os.path.exists(W + '/fz/conv.pos') else []
cand = [r for r in (more or rows) if r[1] == '2']
rng.shuffle(cand)
opts = [] if tables == 'none' else ['setoption name SyzygyPath value ' + ':'.join(S + '/' + t for t in tables.split(','))]
e = Engine(jar, opts)
def defend(b):
    best = None
    for m in b.legal_moves:
        zeroing = b.is_zeroing(m); b.push(m)
        if b.is_checkmate(): key = (3, 0)
        elif b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock >= 100 or b.is_repetition(3): key = (2, 0)
        else:
            w = -tb.probe_wdl(b)  # for the defender
            z = tb.probe_dtz(b)
            if w >= -1: key = (1, 0)
            else: key = (0, 1000 if False else abs(z) - (1000 if zeroing else 0))
        b.pop()
        if best is None or key > best[0]: best = (key, m)
    return best[1]
st = collections.Counter(); games = 0
for r in cand:
    if games >= ng: break
    start = chess.Board(r[0]); start.halfmove_clock = 0
    if start.is_checkmate() or start.is_stalemate(): continue
    games += 1
    e.send('ucinewgame'); e.send('isready'); e.wait('readyok')
    b = chess.Board(start.fen()); moves = []; winner = b.turn
    out = 'open'
    for ply in range(240):
        if b.is_checkmate(): out = 'won' if b.turn != winner else 'lost'; break
        if b.is_stalemate(): out = 'stale'; break
        if b.is_insufficient_material(): out = 'insuf'; break
        if b.halfmove_clock >= 100: out = 'fifty'; break
        if b.is_repetition(3): out = 'rep'; break
        if b.turn == winner:
            lines = e.go('position fen ' + start.fen() + (' moves ' + ' '.join(moves) if moves else ''), 'go nodes ' + nodes)
            mv = chess.Move.from_uci(lines[-1].split()[1])
        else:
            mv = defend(b)
        b.push(mv); moves.append(mv.uci())
    st[out] += 1
    if out != 'won' and st[out] <= 3: print('FAIL', out, start.fen(), 'end', b.fen(), r[3].strip(), flush=True)
e.close()
print(os.path.basename(jar), tables, dict(st))
