#!/usr/bin/env python3
"""The other early ends through the UCI jar: stop, a stopped ponder search, movetime 1. Usage: uci_stops.py JAR

The stop is written together with the go command, and movetime 1 depends on the machine, so each case also prints
whether any depth was completed."""
import subprocess
import sys

POSITION = 'position fen 4k3/8/8/N2q4/4P3/8/8/4K3 w - - 0 1'
CASES = [('go infinite, stop', ['go infinite', 'stop']),
         ('go ponder, stop', ['go ponder wtime 1000 btime 1000', 'stop']),
         ('go movetime 1', ['go movetime 1'])]
engine = subprocess.Popen(['java', '-jar', sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True)


def send(*lines):
    engine.stdin.write(''.join(line + '\n' for line in lines))
    engine.stdin.flush()


def read_until(prefix, seen=None):
    while True:
        line = engine.stdout.readline()
        assert line, 'engine ended'
        if seen is not None:
            seen.append(line)
        if line.startswith(prefix):
            return line.strip()


send('uci')
read_until('uciok')
for name, commands in CASES:
    send('ucinewgame')
    send(POSITION)
    send('isready')
    read_until('readyok')
    seen = []
    send(*commands)
    best = ' '.join(read_until('bestmove', seen).split()[:2])
    completed = any(line.startswith('info depth') for line in seen)
    print(name, '->', best, '(a depth line was sent)' if completed else '(no depth line)')
send('quit')
engine.wait()
