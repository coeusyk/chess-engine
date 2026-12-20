"""Search one position on several builds over UCI and print every iteration's depth, nodes, score and first move.

Usage: python compare.py FEN NODES NETWORK label=JAR[:OFF] ...  (OFF is a vex.off value, e.g. razoring)
"""
import os
import subprocess
import sys

fen, nodes, net = sys.argv[1], sys.argv[2], sys.argv[3]
for spec in sys.argv[4:]:
    label, rest = spec.split('=', 1)
    jar, _, off = rest.partition(':')
    env = dict(os.environ)
    env.pop('JDK_JAVA_OPTIONS', None)
    if off:
        env['JDK_JAVA_OPTIONS'] = '-Dvex.off=' + off
    p = subprocess.Popen(['java', '--add-modules', 'jdk.incubator.vector', '-jar', jar], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
    # The options of the registered tactical harness (step1.py), then its re-search command.
    p.stdin.write('setoption name Threads value 1\nsetoption name Hash value 64\nsetoption name OwnBook value false\n'
                  'setoption name SyzygyOnline value false\nsetoption name StrictNnue value true\n'
                  'setoption name EvalFile value %s\nsetoption name EvalType value NNUE\nisready\nucinewgame\n'
                  'position fen %s\ngo nodes %s movetime 120000\n' % (net, fen, nodes))
    p.stdin.flush()
    rows = []
    for line in p.stdout:
        t = line.split()
        if t[:1] == ['info'] and 'depth' in t and 'nodes' in t and 'score' in t:
            i = t.index('score')
            rows.append((int(t[t.index('depth') + 1]), int(t[t.index('nodes') + 1]), t[i + 1] + ' ' + t[i + 2],
                         t[t.index('pv') + 1] if 'pv' in t else '-'))
        if t[:1] == ['bestmove']:
            rows.append(('best', t[1]))
            break
    p.stdin.write('quit\n')
    p.stdin.flush()
    p.wait(timeout=30)
    print('==', label, off or '-')
    for r in rows:
        print('  ', *r)
