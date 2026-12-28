#!/usr/bin/env python3
"""The arithmetic behind the workload recommendation. Usage: workload.py match.pgn
(match.pgn is lab/g1/match.pgn; the other inputs are read from the folder of this script). Standard library only.

Inputs that are not recomputed here: the standard error of the 2,000 game screen that match.pgn comes from (5.6 Elo,
2026-12-25 mate verification record) and the counts of answers without a completed depth of PR #603 (24 games a run,
both sides, simulated clock, not stated to be native).
"""
import contextlib
import io
import math
import os
import re
import runpy
import statistics
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def screen():
    for line in open(os.path.join(HERE, 'exposure-summary.txt'), encoding='utf-8'):
        f = line.rstrip('\n').split('\t')
        if f[0] == 'all 5+0.05 current':
            choice, hits, upper, games = int(f[1]), int(f[2]), float(f[3]), int(f[5])
    moves = choice / games / 2
    expected, limit = hits / choice * moves * 2000, upper * moves * 2000
    elo = 400 / math.log(10) / 0.25 / 2000
    print('1. A screen of 2,000 games at 5+0.05, changed build')
    print('moves with two or more legal moves per game and build\t%.1f' % moves)
    print('unscored answers expected at the pooled rate\t%.3f' % expected)
    print('one sided 95 percent upper limit\t%.3f' % limit)
    print('most Elo one changed answer can add (one point of 2,000 games at an even score)\t%.3f' % elo)
    print('most Elo of the expected answers, and of the upper limit\t%.3f\t%.3f' % (expected * elo, limit * elo))
    print('most Elo of six answers, one per engine process of the changed build\t%.1f' % (6 * elo))
    print('standard error of the screen, Elo\t5.6')
    print()


def positions():
    argv = sys.argv
    sys.argv = ['d4_check.py'] + [os.path.join(HERE, n) for n in ('answers-base.tsv', 'answers-fix.tsv', 'judged.tsv')]
    with contextlib.redirect_stdout(io.StringIO()):
        d4 = runpy.run_path(os.path.join(HERE, 'd4_check.py'))
    sys.argv = argv
    base, fix, judged, clamp = d4['base'], d4['fix'], d4['judged'], d4['clamp']
    print('2. Spread of D4 (old loss minus new loss per position, centipawns, depth 9 judge of Vex)')
    print('evaluator\tpolls\tpositions\tother_answer\tmean\tsd\tdetected_with_1400\tpositions_for_30')
    z = 1.6449 + 1.2816  # one sided 5 percent, power 90 percent
    for evaluator in ('classical', 'nnue'):
        for polls in (2000, 50000):
            gain, other = [], 0
            for key in sorted(base):
                if key[1:] != (evaluator, polls):
                    continue
                unrestricted, scores = judged[key[:2]]
                old, new = scores[base[key][0]], scores[fix[key][0]]
                best = max(clamp(unrestricted), clamp(old), clamp(new))
                loss_old, loss_new = (min(1000, max(0, best - clamp(s))) for s in (old, new))
                gain.append(loss_old - loss_new)
                other += base[key][0] != fix[key][0]
            sd = statistics.stdev(gain)
            print('\t'.join([evaluator, str(polls), str(len(gain)), str(other), '%.1f' % (sum(gain) / len(gain)),
                             '%.1f' % sd, '%.1f' % (z * sd / math.sqrt(1400)), str(math.ceil((z * sd / 30) ** 2))]))
    print()


def hours(pgn):
    text = open(pgn, encoding='utf-8').read()
    durations, starts, ends = [], [], []
    for tag, value in re.findall(r'(?m)^\[(GameDuration|GameStartTime|GameEndTime) "([^"]*)"\]', text):
        if tag == 'GameDuration':
            h, m, s = value.split(':')
            durations.append(int(h) * 3600 + int(m) * 60 + int(s))
        else:
            (starts if tag == 'GameStartTime' else ends).append(datetime.fromisoformat(value.split()[0]))
    print('3. Host time')
    print('measured, match.pgn: %d games, mean %.1f s a game, %.2f h from the first start to the last end'
          % (len(durations), statistics.mean(durations), (max(ends) - min(starts)).total_seconds() / 3600))
    for name, base in (('1+0', 1), ('10+0', 10), ('60+0', 60)):
        print('not measured, %s: the two clocks allow at most %.2f h for 2,000 games, 6 at a time, overhead not counted'
              % (name, 2 * base * 2000 / 6 / 3600))
    print()
    print('4. Answers without a completed depth per game and build, PR #603, 10+0, 6 games at a time (an upper end for'
          ' unscored answers in those runs)')
    for name, count in (('Classical', 30 + 1), ('Empyrean I', 38 + 51)):
        print('%s\t%.2f' % (name, count / 24 / 2))


if __name__ == '__main__':
    screen()
    positions()
    hours(sys.argv[1])
