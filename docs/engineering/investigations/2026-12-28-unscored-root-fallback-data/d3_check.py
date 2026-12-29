#!/usr/bin/env python3
"""D3: compares the poll cut sweep of the baseline and of the change. Usage: d3_check.py BASE.tsv FIX.tsv"""
import collections
import sys

KEY = 6  # position, table, evaluator, restriction, start depth, cut
base = {tuple(f[:KEY]): f for f in (l.rstrip('\n').split('\t') for l in open(sys.argv[1]))}
fix = {tuple(f[:KEY]): f for f in (l.rstrip('\n').split('\t') for l in open(sys.argv[2]))}
assert set(base) == set(fix), 'the two sweeps do not have the same cuts'

failures = collections.defaultdict(list)
count = collections.Counter()
for key, b in base.items():
    f = fix[key]
    answer_b, depth_b, score_b, state_b, first_b, legal_b, generated_b = b[6:13]
    answer_f, depth_f, score_f, state_f, first_f, legal_f, generated_f = f[6:13]
    count['cuts'] += 1
    if (state_b, first_b, depth_b, score_b) != (state_f, first_f, depth_f, score_f):
        failures['state, oracle, depth or score differ'].append(key)
    if legal_f != 'legal':
        failures['illegal or outside searchmoves'].append(key)
    if key[0] in ('checkmate', 'stalemate'):
        count['terminal'] += 1
        if answer_f != '0000' or answer_b != '0000':
            failures['terminal root answered a move'].append(key)
    elif state_b == 'scored':
        count['scored'] += 1
        if answer_f != answer_b:
            failures['scored answer differs'].append(key)
    else:
        count['unscored'] += 1
        count['unscored where the answer changed'] += answer_f != answer_b
        count['unscored where the baseline gave the first searched move'] += answer_b == first_b
        if answer_f != first_f:
            failures['unscored answer is not the first searched move'].append(key)

states = {k[:2] for k in base}
print('positions and table states', len(states), 'cold', sum(s[1] == 'cold' for s in states),
      'warm', sum(s[1] == 'warm' for s in states))
for name, n in sorted(count.items()):
    print(name, n)
for name, keys in failures.items():
    print('FAIL', name, len(keys), keys[:5])
print('D3', 'met' if not failures else 'NOT MET')
