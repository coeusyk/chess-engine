#!/usr/bin/env python3
"""Not a criterion, added after review: D4's sign test with one observation per game, since positions of one game are
related. A game counts as better when the sum of its old losses exceeds the sum of its new losses.

Usage: d4_by_game.py ANSWERS_BASE ANSWERS_FIX JUDGED
"""
import contextlib
import io
import os
import runpy
import sys

with contextlib.redirect_stdout(io.StringIO()):
    d4 = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'd4_check.py'))
base, fix, judged, clamp = d4['base'], d4['fix'], d4['judged'], d4['clamp']

print('positions', len({key[0] for key in base}), 'games', len({key[0].split('-')[0] for key in base}), sep='\t')
print('evaluator\tpolls\tbetter\tworse\tequal\tp')
for evaluator in ('classical', 'nnue'):
    for polls in (2000, 50000):
        gain = {}
        for key in base:
            position, cell_evaluator, cell_polls = key
            if (cell_evaluator, cell_polls) != (evaluator, polls):
                continue
            unrestricted, scores = judged[(position, evaluator)]
            old, new = scores[base[key][0]], scores[fix[key][0]]
            best = max(clamp(unrestricted), clamp(old), clamp(new))
            loss_old, loss_new = (min(1000, max(0, best - clamp(s))) for s in (old, new))
            game = position.split('-')[0]
            gain[game] = gain.get(game, 0) + loss_old - loss_new
        better = sum(v > 0 for v in gain.values())
        worse = sum(v < 0 for v in gain.values())
        print(evaluator, polls, better, worse, len(gain) - better - worse, '%.2e' % d4['sign_test'](better, worse),
              sep='\t')
