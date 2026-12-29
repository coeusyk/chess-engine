#!/usr/bin/env python3
"""A deterministic unscored answer through the UCI jar: go nodes 1. Usage: uci_nodes1.py JAR"""
import subprocess
import sys

POSITION = 'position fen 4k3/8/8/N2q4/4P3/8/8/4K3 w - - 0 1'
CASES = ['go nodes 1', 'go nodes 1 searchmoves a5b7 e4d5', 'go nodes 1 searchmoves e1f1 e1f2',
         'go depth 6']
engine = subprocess.Popen(['java', '-jar', sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True)


def send(line):
    engine.stdin.write(line + '\n')
    engine.stdin.flush()


def read_until(prefix):
    while True:
        line = engine.stdout.readline()
        assert line, 'engine ended'
        if line.startswith(prefix):
            return line.strip()


send('uci')
read_until('uciok')
for case in CASES:
    send('ucinewgame')
    send(POSITION)
    send('isready')
    read_until('readyok')
    send(case)
    print(case, '->', ' '.join(read_until('bestmove').split()[:2]))
send('quit')
engine.wait()
