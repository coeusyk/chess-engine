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
for l in open(W + '/fz/five1.pos'):
    f, w, z, n = l.strip().split('|')
    rows.append((f, int(w), n))
rng.shuffle(rows); rows = rows[:N]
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
        if ranks and best != 0: st['nonzero'] += 1
        if got != want:
            st['diff'] += 1
            if st['diff'] <= 6: print('DIFF', fen, w, 'want', sorted(want), 'got', sorted(got))
e.close()
print(len(rows), dict(st))
