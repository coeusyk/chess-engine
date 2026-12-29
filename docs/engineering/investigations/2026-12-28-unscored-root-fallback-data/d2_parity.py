#!/usr/bin/env python3
"""D2: the bench positions at a fixed depth through the UCI jar. Writes every info line without time and nps.

Usage: d2_parity.py JAR FENS DEPTH Classical|NNUE OUT [NETWORK]
"""
import subprocess
import sys

jar, fens, depth, evaluator, out = sys.argv[1:6]
positions = [l.split('\t')[0].strip() for l in open(fens) if l.strip() and not l.startswith('#')]

engine = subprocess.Popen(['java', '--add-modules', 'jdk.incubator.vector', '-jar', jar],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)


def send(line):
    engine.stdin.write(line + '\n')
    engine.stdin.flush()


def read_until(prefix):
    lines = []
    while True:
        line = engine.stdout.readline()
        if not line:
            raise SystemExit('engine ended: ' + ' | '.join(lines[-5:]))
        line = line.rstrip('\n')
        lines.append(line)
        if line.startswith(prefix):
            return lines


def strip(line):
    fields = line.split()
    kept = []
    skip = False
    for field in fields:
        if skip:
            skip = False
        elif field in ('time', 'nps'):
            skip = True
        else:
            kept.append(field)
    return ' '.join(kept)


send('uci')
read_until('uciok')
send('setoption name Hash value 16')
if evaluator == 'NNUE':
    send('setoption name EvalFile value ' + sys.argv[6])
send('setoption name EvalType value ' + evaluator)
send('isready')
read_until('readyok')
with open(out, 'w') as f:
    for number, fen in enumerate(positions, 1):
        send('ucinewgame')
        send('position fen ' + fen)
        send('isready')
        read_until('readyok')
        send('go depth ' + depth)
        for line in read_until('bestmove'):
            if line.startswith('bestmove') or (line.startswith('info') and ' depth ' in line):
                f.write('%d\t%s\n' % (number, strip(line)))
            elif line.startswith('info string'):
                f.write('%d\t%s\n' % (number, line))
send('quit')
engine.wait()
