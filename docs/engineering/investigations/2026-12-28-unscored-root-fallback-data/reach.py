#!/usr/bin/env python3
"""Where an unscored answer can happen. Usage: reach.py first-move-polls.tsv.gz

1. The hard limit of TimeManager by clock and move number, for develop a417664c and for PR #603 (a75d0587), and the
   highest clock at which it is at or below a few values.
2. The move from which a game without a long pause has so little clock, with every move spending its soft or its hard limit.
3. The polls the first root move needs in positions of lab/g1/match.pgn, and the answers that the tree alone would leave
   unscored at assumed poll rates. A poll is one call of the hard stop. Poll p is taken to come p / rate ms after "go".
Standard library only. A machine's poll rate was not measured.
"""
import gzip
import sys

HARD_LIMITS = (1, 5, 10, 35, 50, 100)
RATES = (50, 100, 300)
CONTROLS = (('5+0.05', 5000, 50), ('10+0', 10000, 0), ('60+0', 60000, 0), ('60+0.01', 60000, 10))


def trunc_div(a, b):
    """Java's long division."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def limits(rule, clock, inc, k, overhead=30):
    """TimeManager.configureClock: (soft, hard) in ms."""
    divisor = max(15, min(40, 50 - max(0, k)))
    soft = trunc_div(clock, divisor) + trunc_div(inc * 3, 4) - overhead
    hard = min(trunc_div(clock, 3), soft * 2) - overhead
    if rule == 'develop':
        soft_l = max(soft, 50)
        hard_l = max(hard, soft_l + 50)
    else:
        floor = max(0, min(50, inc))
        soft_l = max(soft, max(floor, 1))
        hard_l = max(hard, max(soft_l + floor, 5))
    cap = max(1, trunc_div(clock - overhead, 2))
    return min(soft_l, cap), min(hard_l, cap)


def highest_clock(rule, inc, k, bound):
    best = 0
    for clock in range(1, 20001):
        if limits(rule, clock, inc, k)[1] <= bound:
            best = clock
    return best


def play(rule, base, inc, spend):
    """Clock before each move of one side, every move costing its soft or hard limit and nothing else, 200 moves at most."""
    clock, k, out = base, 0, []
    while k < 200 and clock >= 0:
        soft, hard = limits(rule, clock, inc, k)
        out.append((k, clock, hard))
        clock -= soft if spend == 'soft' else hard
        if clock < 0:
            return out, k
        clock += inc
        k += 1
    return out, None


def main():
    print('1. Highest clock in ms at which the hard limit is at most H ms (0: never)')
    print('rule\tincrement_ms\tmove_number\t' + '\t'.join('H=%d' % h for h in HARD_LIMITS))
    for rule in ('develop', '603'):
        for inc in (50, 10, 0):
            for k in (10, 40, 100):
                print('\t'.join([rule, str(inc), str(k)] + [str(highest_clock(rule, inc, k, h)) for h in HARD_LIMITS]))

    print()
    print('2. A side\'s move of the game from which its hard limit is at most H ms, when every move so far spent its soft or')
    print('   its hard limit and nothing else; "-" never in 200 moves, "out" the move that uses up the clock')
    print('control\trule\tspends\t' + '\t'.join('H=%d' % h for h in HARD_LIMITS) + '\tout')
    for name, base, inc in CONTROLS:
        for rule in ('develop', '603'):
            for spend in ('soft', 'hard'):
                game, out = play(rule, base, inc, spend)
                firsts = [next((str(k + 1) for k, _, hard in game if hard <= h), '-') for h in HARD_LIMITS]
                print('\t'.join([name, rule, spend] + firsts + ['-' if out is None else str(out + 1)]))

    opener = gzip.open if sys.argv[1].endswith('.gz') else open
    with opener(sys.argv[1], 'rt', encoding='utf-8') as f:
        head = f.readline().rstrip('\n').split('\t')
        rows = [dict(zip(head, line.rstrip('\n').split('\t'))) for line in f]
    sets = {'low: clock below 400 ms': [r for r in rows if 'low' in r['sets']],
            'spread: plies 40, 120, 200, 280': [r for r in rows if 'spread' in r['sets']]}

    print()
    print('3a. Polls before the first root move is scored, and until depth 1 is complete (cold table)')
    print('set\tpositions\tevaluator\tcount\tmedian\tp99\tp999\tmax')
    for name, part in sets.items():
        for evaluator in ('classical', 'nnue'):
            for count in ('first', 'depth1'):
                values = sorted(int(r['%s_%s' % (count, evaluator)]) for r in part)
                at = lambda q: values[min(len(values) - 1, int(q * len(values)))]
                print('\t'.join([name, str(len(part)), evaluator, count, str(at(0.5)), str(at(0.99)), str(at(0.999)),
                                 str(values[-1])]))

    print()
    print('3b. Share of positions whose first root move does not fit a hard limit of H ms: polls >= H * rate')
    print('set\tevaluator\tpolls_per_ms\t' + '\t'.join('H=%d' % h for h in HARD_LIMITS))
    for name, part in sets.items():
        for evaluator in ('classical', 'nnue'):
            for rate in RATES:
                shares = [sum(int(r['first_' + evaluator]) >= h * rate for r in part) / len(part) for h in HARD_LIMITS]
                print('\t'.join([name, evaluator, str(rate)] + ['%.4f%%' % (100 * s) for s in shares]))

    print()
    print('3c. The moves of the match with a clock below 400 ms, each with the hard limit of its own clock and move number:')
    print('    unscored answers the tree alone would give (the match was played with the NNUE evaluator; the count of the')
    print('    match itself is 0). "low" takes every clock at the bottom of its rounding error.')
    part = sets['low: clock below 400 ms']
    print('evaluator\tpolls_per_ms\tmoves\tat_clock\tat_low_end_of_clock')
    for evaluator in ('nnue', 'classical'):
        for rate in (10, 20) + RATES:
            totals = []
            for shift in (0, 1):
                hits = 0
                for r in part:
                    clock = max(1, int(r['clock_ms']) - shift * int(r['error_ms']))
                    hard = limits('develop', clock, 50, int(r['move_number']))[1]
                    hits += int(r['first_' + evaluator]) >= hard * rate
                totals.append(hits)
            print('\t'.join([evaluator, str(rate), str(len(part)), str(totals[0]), str(totals[1])]))
    below = [sum(int(r['clock_ms']) < c for r in part) for c in (42, 100, 132, 231)]
    print('moves of these with a clock below 42 / 100 / 132 / 231 ms: ' + ' / '.join(map(str, below)))


if __name__ == '__main__':
    main()
