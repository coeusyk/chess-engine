import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine
# usage: one.py JAR syzpath gocmd position [position...]
jar, path, gocmd = sys.argv[1:4]
e = Engine(jar, ['setoption name SyzygyPath value ' + path] if path else [])
for p in sys.argv[4:]:
    print('>>', p)
    for l in e.go(p if p.startswith('position') else 'position fen ' + p, gocmd): print(l[:220])
e.close()
