#!/usr/bin/env python3
"""Scripted UCI engine: completes depth 7 at cp 30 with e2e4, then prints one scenario line, then plays e2e4 / e7e5.

    cutechess-cli -engine name=A cmd=./stub_engine.py arg=suffix -engine name=B cmd=./stub_engine.py arg=none \\
        -each proto=uci tc=10+0.1 -maxmoves 1 -games 1 -pgnout suffix.pgn

Scenarios: none, plain, suffix, prefix, totals. The comment of 1. e4 in the PGN is the result.
"""
import sys

LAST = {
    "none": "",
    "plain": "info depth 8 seldepth 9 score cp -55 nodes 900 nps 9000 time 90 hashfull 1 pv d2d4 d7d5",
    "suffix": "info depth 8 seldepth 9 score cp -55 upperbound nodes 900 nps 9000 time 90 hashfull 1 pv d2d4 d7d5",
    "prefix": "info depth 8 seldepth 9 score upperbound cp -55 nodes 900 nps 9000 time 90 hashfull 1 pv d2d4 d7d5",
    "totals": "info nodes 900 nps 9000 time 90 hashfull 1",
}[sys.argv[1]]
black = False
for line in sys.stdin:
    w = line.split()
    if not w:
        continue
    if w[0] == "uci":
        print("id name stub-" + sys.argv[1] + "\nuciok")
    elif w[0] == "isready":
        print("readyok")
    elif w[0] == "position":
        black = "moves" in w and (len(w) - w.index("moves") - 1) % 2 == 1
    elif w[0] == "go":
        mv = "e7e5" if black else "e2e4"
        print("info depth 7 seldepth 8 score cp 30 nodes 500 nps 9000 time 50 hashfull 1 pv " + mv)
        if LAST and not black:
            print(LAST)
        print("bestmove " + mv)
    elif w[0] == "quit":
        break
    sys.stdout.flush()
