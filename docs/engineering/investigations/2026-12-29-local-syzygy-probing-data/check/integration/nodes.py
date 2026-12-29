import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine, infos
W = '@WORK@/work/a-verify2'
S = '@SHARED@/tb'
fens = []
for l in open(W + '/fz/six.jsonl'):
    r = json.loads(l)
    if any(k == 'cp' and v >= 99616 for d, k, v, pv in r['infos']): fens.append(r['fen'])
fens = fens[:30]
a = Engine(W + '/dev.jar'); b = Engine(W + '/new.jar', ['setoption name SyzygyPath value ' + S + '/men34:' + S + '/men5'])
tot = [0, 0]; worst = []
for f in fens:
    n = []
    for i, e in enumerate((a, b)):
        e.send('ucinewgame'); e.send('isready'); e.wait('readyok')
        out = e.go('position fen ' + f, 'go depth 10 nodes 3000000')
        nn = [int(m.group(1)) for l in out for m in [re.search(r' nodes (\d+)', l)] if m]
        dd = [d for d, k, v, pv, _ in infos(out)]
        n.append((nn[-1] if nn else 0, dd[-1] if dd else 0))
    tot[0] += n[0][0]; tot[1] += n[1][0]; worst.append((n[1][0] / max(1, n[0][0]), n, f))
worst.sort(reverse=True)
print('positions', len(fens), 'nodes dev', tot[0], 'new', tot[1], 'ratio', tot[1] / tot[0])
for w in worst[:4]: print(w)
