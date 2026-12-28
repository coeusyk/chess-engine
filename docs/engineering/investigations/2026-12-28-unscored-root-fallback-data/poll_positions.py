#!/usr/bin/env python3
"""The positions of lab/g1/match.pgn for the poll counts. Usage: poll_positions.py match.pgn OUT.tsv

Every move with two or more legal moves and a rebuilt clock below 400 ms ("low"), and the positions after 40, 120,
200 and 280 half moves of every game that has them ("spread"), with the clock the engine had and the move number that
UciApplication passes to TimeManager. Needs python-chess (run with 1.11.2).
"""
import re
import sys

import chess

TOKEN = re.compile(r'\{[^}]*\}|\d+\.+|1-0|0-1|1/2-1/2|\*|[^\s{}]+')
TIME = re.compile(r'(\d+(?:\.\d+)?)(m?)s')

text = open(sys.argv[1], encoding='utf-8').read().replace('\r', '')
with open(sys.argv[2], 'w', encoding='utf-8') as out:
    for game, block in enumerate((b for b in re.split(r'(?=\[Event ")', text) if b.startswith('[Event ')), 1):
        tags = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', block))
        board = chess.Board(tags['FEN'])
        clock, error = {True: 5000.0, False: 5000.0}, {True: 0.0, False: 0.0}
        tokens = TOKEN.findall(block.split('\n\n', 1)[1])
        ply = 0
        for i, token in enumerate(tokens):
            if token[0] == '{' or re.fullmatch(r'\d+\.+|1-0|0-1|1/2-1/2|\*', token):
                continue
            comment = tokens[i + 1][1:-1] if i + 1 < len(tokens) and tokens[i + 1][0] == '{' else ''
            side = board.turn
            sets = []
            if clock[side] < 400:
                sets.append('low')
            if ply in (40, 120, 200, 280):
                sets.append('spread')
            if sets and board.legal_moves.count() > 1:
                out.write('%s\t%d\t%d\t%d\t%.0f\t%.0f\t%s\n' % (','.join(sets), game, ply, max(1, board.fullmove_number) - 1,
                                                            clock[side], error[side], board.fen()))
            m = TIME.search(comment)
            if m:
                value, ms = m[1], m[2] == 'm'
                digits = len(value.split('.')[1]) if '.' in value else 0
                scale = 1 if ms else 1000
                clock[side] -= float(value) * scale
                unit = scale * 10 ** -digits
                error[side] += 0.0 if unit <= 1 else unit / 2
            clock[side] += 50
            board.push_san(token)
            ply += 1
