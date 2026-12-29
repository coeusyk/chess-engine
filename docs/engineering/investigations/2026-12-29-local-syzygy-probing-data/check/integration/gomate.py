# usage: gomate.py NPOS NODES : mate in N by the reference without tables; the candidate with 3-4 man tables (5-man roots, probes below)
import sys, os, chess, chess.syzygy, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine, infos
W = '@WORK@/work/a-verify2'
S = '@SHARED@/tb'
npos, nodes = int(sys.argv[1]), sys.argv[2]
rows = [l.split('|') for l in open(W + '/fz/five1.pos') if l.strip()]
rows = [r for r in rows if r[1] == '2']
dev = Engine(W + '/dev.jar'); new = Engine(W + '/new.jar', ['setoption name SyzygyPath value ' + S + '/men34'])
st = collections.Counter(); used = 0
def run(e, fen, cmd):
    e.send('ucinewgame'); e.send('isready'); e.wait('readyok')
    e.send('position fen ' + fen); e.send(cmd)
    out = []
    try: out = e.wait('bestmove', 4)
    except TimeoutError:
        e.send('stop'); out = e.wait('bestmove', 20); return None, out
    inf = infos(out)
    return inf, out
for r in rows:
    if used >= npos: break
    fen = r[0]
    b = chess.Board(fen)
    di, do = run(dev, fen, 'go depth 10 nodes ' + nodes)
    if not di: continue
    mates = [v for d, k, v, pv, _ in di if k == 'mate' and v > 1]
    if not mates: continue
    n = mates[-1]
    if n > 8: continue
    used += 1
    ri, ro = run(dev, fen, f'go mate {n} nodes {nodes}0')
    ni, no = run(new, fen, f'go mate {n} nodes {nodes}0')
    def res(inf):
        if inf is None: return 'held'
        m = [(d, v) for d, k, v, pv, _ in inf if k == 'mate' and 0 < v <= n]
        return ('found', m[0][0]) if m else ('none', inf[-1][1], inf[-1][2], inf[-1][0])
    a, c = res(ri), res(ni)
    ak = a if isinstance(a, str) else a[0]; ck = c if isinstance(c, str) else c[0]
    st[(ak, ck)] += 1
    if ak == 'found' and ck == 'found': st['dev-depth-sum'] += a[1]; st['new-depth-sum'] += c[1]; st['deeper'] += c[1] > a[1]; st['shallower'] += c[1] < a[1]
    if ak != ck: print('DIFF', n, fen, a, c, flush=True)
print(used, dict(st))
