# usage: run.py JAR POSFILE SYZYGYPATH NODES OUT [newgame=1] [threads] [evaltype]
import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine, infos
jar, pf, path, nodes, out = sys.argv[1:6]
newgame = int(sys.argv[6]) if len(sys.argv) > 6 else 1
threads = sys.argv[7] if len(sys.argv) > 7 else '1'
ev = sys.argv[8] if len(sys.argv) > 8 else 'classical'
opts = ['setoption name SyzygyPath value ' + path, 'setoption name Threads value ' + threads]
if ev == 'nnue':
    opts += ['setoption name EvalType value NNUE', 'setoption name EvalFile value @REPO@/networks/empyrean-1/empyrean-1.nnue']
e = Engine(jar, opts)
with open(out, 'w') as fh:
    for line in open(pf):
        fen = line.split('|')[0].strip()
        if not fen: continue
        if newgame: e.send('ucinewgame'); e.send('isready'); e.wait('readyok')
        lines = e.go('position fen ' + fen, 'go nodes ' + nodes)
        inf = infos(lines)
        fh.write(json.dumps({'fen': fen, 'row': line.strip(), 'infos': [(d, k, v, pv) for d, k, v, pv, _ in inf], 'best': lines[-1].split()[1], 'errors': [l for l in lines if 'Exception' in l or 'error' in l.lower()]}) + '\n')
        fh.flush()
e.close()
