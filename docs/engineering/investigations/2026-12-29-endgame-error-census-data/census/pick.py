#!/usr/bin/env python3
"""Compact print of the subset of errors quoted in the report: every Empyrean I error, every 3-man error that
changed the recorded result."""
import csv
csv.field_size_limit(10**9)
rows = list(csv.DictReader(open('out/errors.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE))
kind = dict(l.split('\t') for l in open('out/errors_kind.tsv').read().split('\n')[1:] if l)
W = {'1': 'win', '0': 'draw', '-1': 'loss'}
def short(g):
    return (g.replace('2026-12-25-mate-verification-data/desktop/run-empyrean/match', 'mateverify-empyrean')
             .replace('2026-12-25-mate-verification-data/desktop/run-classical/match', 'mateverify-classical')
             .replace('2026-12-15-release-081-qualification-data/', 'rel081/').replace('tools/results/phase21-stage6/20261011T061318503Z-b5a507c6/match', 'phase21-stage6')
             .replace('2026-12-10-spsa-480-production-data/', 'spsa480/').replace('2026-12-09-spsa-recovery-loop-data/', 'spsa-loop/')
             .replace('2026-12-11-eval-candidates-screen-data/', 'screen/').replace('2026-12-15-', '').replace('2026-12-08-', '').replace('2026-12-09-', '').replace('/match#', '#').replace('/out#', '#'))
def line(r):
    v = r['mover_engine']
    ev = 'Empyrean I' if 'Empyrean' in v else 'Classical'
    build = v.split(' (jar')[0]
    print(' | '.join([r['error_no'], short(r['game_id']), r['fen'], r['san'] + ' (' + r['uci'] + ')', W[r['before']], W[r['after']], r['men'],
                      build + ', ' + ev, r['material'] + ' clk ' + r['halfmove_clock'] + '; ' + r['game_result'] + ' ' + r['game_ending'] + '; changed: ' + r['result_changed'] + ('' if kind[r['error_no']] == 'table outcome' else '; ' + kind[r['error_no']])]))
emp = [r for r in rows if 'Empyrean' in r['mover_engine']]
three = [r for r in rows if r['men'] == '3' and r['result_changed'].startswith('yes')]
print('EMPYREAN', len(emp))
for r in emp: line(r)
print('THREE', len(three))
for r in three: line(r)
