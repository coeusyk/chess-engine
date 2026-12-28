#!/usr/bin/env python3
"""D4: the loss of the old and the new loop head answer, per cell, and the three bars of the preregistration.

Usage: d4_check.py ANSWERS_BASE ANSWERS_FIX JUDGED
"""
import sys
from math import comb


def read_answers(path):
    out = {}
    for line in open(path):
        position, evaluator, polls, move, table = line.rstrip('\n').split('\t')
        out[(position, evaluator, int(polls))] = (move, table)
    return out


base, fix = read_answers(sys.argv[1]), read_answers(sys.argv[2])
assert set(base) == set(fix)
judged = {}
for line in open(sys.argv[3]):
    f = line.rstrip('\n').split('\t')
    judged[(f[0], f[1])] = (int(f[2]), {m: int(s) for m, s in (x.rsplit(':', 1) for x in f[3:])})


def clamp(score):
    return max(-2000, min(2000, score))


def sign_test(better, worse):
    """Exact two sided binomial p with probability one half, ties left out."""
    n = better + worse
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(0, min(better, worse) + 1))
    return min(1.0, 2 * tail / 2 ** n)


def summary(keys):
    old, new = [], []
    for key in keys:
        position, evaluator, _ = key
        unrestricted, scores = judged[(position, evaluator)]
        move_old, move_new = base[key][0], fix[key][0]
        best = max(clamp(unrestricted), clamp(scores[move_old]), clamp(scores[move_new]))
        old.append(min(1000, max(0, best - clamp(scores[move_old]))))
        new.append(min(1000, max(0, best - clamp(scores[move_new]))))
    n = len(keys)
    better = sum(b < a for a, b in zip(old, new))
    worse = sum(b > a for a, b in zip(old, new))
    return dict(n=n, mean_old=sum(old) / n, mean_new=sum(new) / n,
                share_old=sum(x >= 300 for x in old) / n, share_new=sum(x >= 300 for x in new) / n,
                better=better, worse=worse, ties=n - better - worse, p=sign_test(better, worse),
                same_move=sum(base[k][0] == fix[k][0] for k in keys))


HEADER = ('evaluator\tpolls\tpositions\tmean_old\tmean_new\tratio\tshare300_old\tshare300_new\tbetter\tworse\tties'
          '\tsame_move\tp\tbar1\tbar2\tbar3')


def row(evaluator, polls, s):
    bars = (s['mean_new'] <= 0.75 * s['mean_old'], s['share_new'] < s['share_old'],
            s['p'] < 0.01 and s['better'] > s['worse'])
    text = '\t'.join([evaluator, str(polls), str(s['n']), '%.1f' % s['mean_old'], '%.1f' % s['mean_new'],
                      '%.3f' % (s['mean_new'] / s['mean_old']), '%.1f%%' % (100 * s['share_old']),
                      '%.1f%%' % (100 * s['share_new']), str(s['better']), str(s['worse']), str(s['ties']),
                      str(s['same_move']), '%.2e' % s['p']] + ['pass' if b else 'FAIL' for b in bars])
    return text, all(bars)


print(HEADER)
met = True
for evaluator in ('classical', 'nnue'):
    for polls in (2000, 50000):
        keys = sorted(k for k in base if k[1] == evaluator and k[2] == polls)
        text, ok = row(evaluator, polls, summary(keys))
        met &= ok
        print(text)
print('D4', 'met' if met else 'NOT MET')
print()
print('Reported only, not a criterion: the same figures split by whether the table held a root move')
print(HEADER)
for evaluator in ('classical', 'nnue'):
    for polls in (2000, 50000):
        for table in ('table-move', 'no-table-move'):
            keys = sorted(k for k in base if k[1] == evaluator and k[2] == polls and fix[k][1] == table)
            if keys:
                print(table, row(evaluator, polls, summary(keys))[0], sep='\t')
