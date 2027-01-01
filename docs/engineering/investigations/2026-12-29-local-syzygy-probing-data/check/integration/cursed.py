# usage: cursed.py SEED N : kept root moves (MultiPV lines over UCI) against Fathom's best rank on cursed and blessed positions
import sys, os, random, chess, chess.syzygy, subprocess, re, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine, infos
W = '@WORK@/work/a-verify2'
S = '@SHARED@/tb'
FATHOM = '@SHARED@/fathom'
paths = S + '/men34:' + S + '/men5'
seed, N = int(sys.argv[1]), int(sys.argv[2])
tb = chess.syzygy.Tablebase(); tb.add_directory(S + '/men34'); tb.add_directory(S + '/men5')
rng = random.Random(seed)
names = ['KNNvKP', 'KBBvKN', 'KBBvKQ', 'KQPvKQ', 'KBPvKN', 'KBNvKN']
rows = []
tries = 0
while len(rows) < N and tries < 3000000:
    tries += 1
    name = rng.choice(names); a, c = name.split('v')
    b = chess.Board(None); sq = rng.sample(range(64), len(a) + len(c)); i = 0; bad = False; flip = rng.random() < .5
    for side, part in ((True, a), (False, c)):
        for ch in part:
            pt = chess.PIECE_SYMBOLS.index(ch.lower())
            if pt == 1 and chess.square_rank(sq[i]) in (0, 7): bad = True
            b.set_piece_at(sq[i], chess.Piece(pt, side ^ flip)); i += 1
    b.turn = rng.random() < .5
    if bad or not b.is_valid(): continue
    try: w = tb.probe_wdl(b)
    except KeyError: continue
    if abs(w) != 1: continue
    b.halfmove_clock = rng.choice([0, 0, 1, 10, 30, 60])
    rows.append((b.fen(), w, name))
e = Engine(W + '/new.jar', ['setoption name SyzygyPath value ' + paths, 'setoption name MultiPV value 256'])
st = collections.Counter()
for fen, w, name in rows:
    out = subprocess.run([FATHOM, '--path=' + paths, fen], capture_output=True, text=True).stdout
    part = out.split('moves returned from DTZ probe')
    if len(part) < 2: st['nofathom'] += 1; continue
    ranks = {}
    for l in part[1].split('moves returned from WDL probe')[0].split('\n'):
        m = re.match(r'(\S+) rank = (-?\d+)', l)
        if m: ranks[m.group(1)] = int(m.group(2))
    b = chess.Board(fen)
    best = max(ranks.values())
    want = {b.parse_san(s).uci() for s, r in ranks.items() if r == best}
    for rule in ('true',):
        e.send('ucinewgame'); e.send('isready'); e.wait('readyok')
        lines = e.go('position fen ' + fen, 'go depth 1')
        got = {pv[0] for d, k, v, pv, _ in infos(lines) if pv}
        if b.legal_moves.count() == 1: st['forced'] += 1; continue
        st['cmp'] += 1; st['wdl%d' % w] += 1
        if got != want:
            st['diff'] += 1
            if st['diff'] <= 6: print('DIFF', fen, w, 'want', sorted(want), 'got', sorted(got))
e.close()
print(len(rows), dict(st))
