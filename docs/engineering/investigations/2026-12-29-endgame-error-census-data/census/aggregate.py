#!/usr/bin/env python3
"""Join pass-1 and pass-2 records and write every table of the census. Usage: aggregate.py PASS2DIR OUTDIR"""
import json, glob, sys, collections, statistics, os
sys.path.insert(0, '@WORK@/work/d')
from runs import run_of, identity
P2, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
C = collections.Counter
games = []
with open('unique.jsonl') as fh:
    for line in fh:
        games.append(json.loads(line))
p2 = {}
tables5 = None
for p in sorted(glob.glob(f'{P2}/s*.jsonl')):
    with open(p) as fh:
        for line in fh:
            r = json.loads(line)
            if 'tables5' in r:
                tables5 = r['tables5']
                continue
            p2[r['gi']] = r
RES = {'1-0': 1, '0-1': -1, '1/2-1/2': 0, '*': None}
KIND = {'White mates': 'mate', 'Black mates': 'mate', 'White wins by adjudication': 'adj-resign',
        'Black wins by adjudication': 'adj-resign', 'Draw by adjudication': 'adj-draw', 'Draw by 3-fold repetition': 'repetition',
        'Draw by fifty moves rule': 'fifty', 'Draw by insufficient mating material': 'insufficient',
        'Draw by stalemate': 'stalemate', 'No result': 'unterminated'}
KINDS = ['mate', 'adj-resign', 'adj-draw', 'repetition', 'fifty', 'insufficient', 'stalemate', 'unterminated', 'other']
for i, g in enumerate(games):
    g['gi'] = i
    g['set'], _, _ = run_of(g['file'])
    g['R'] = RES[g['headers']['Result']]
    g['kind'] = KIND.get(g['reason'], 'other')
    g['played_out'] = g['set'] in ('time-odds', 'manual-2026-11-27', 'manual-2026-12-05', 'fixture-pgn-pipeline')
    g['short'] = (g['file'].replace('docs/engineering/investigations/', '').replace('.pgn.gz', '').replace('.pgn', '')) + '#' + str(g['idx'])
    g['p'] = p2.get(i)

out = {}
def pct(a, b):
    return f'{100 * a / b:.2f}%' if b else '-'
def table(name, header, rows):
    lines = ['\t'.join(header)] + ['\t'.join(str(x) for x in r) for r in rows]
    out[name] = '\n'.join(lines)
    open(f'{OUT}/{name}.tsv', 'w').write(out[name] + '\n')

N = len(games)
done = [g for g in games if g['R'] is not None]
# ---------- reach ----------
rows = []
for k in (7, 6, 5, 4, 3):
    r = [g for g in games if str(k) in g['entries']]
    rd = [g for g in r if g['R'] is not None]
    plies = sorted(g['entries'][str(k)]['ply'] for g in r)
    q = statistics.quantiles(plies, n=4)
    adj = [g for g in done if not g['played_out']]
    po = [g for g in done if g['played_out']]
    rows.append([f'<={k}', len(r), N, pct(len(r), N), len(rd), len(done), pct(len(rd), len(done)),
                 f'{int(q[0])}/{int(q[1])}/{int(q[2])}', f'{sum(str(k) in g["entries"] for g in adj)}/{len(adj)} ({pct(sum(str(k) in g["entries"] for g in adj), len(adj))})',
                 f'{sum(str(k) in g["entries"] for g in po)}/{len(po)} ({pct(sum(str(k) in g["entries"] for g in po), len(po))})'])
table('reach', ['men', 'games', 'of_all', 'share', 'completed', 'of_completed', 'share_completed', 'entry_ply_q1/median/q3',
                'sets_with_adjudication', 'sets_played_out(time-odds,manual,2 fixture)'], rows)
# per set
sets = collections.OrderedDict()
for g in games:
    sets.setdefault(g['set'], []).append(g)
rows = []
for s, gs in sets.items():
    rows.append([s, len(gs)] + [sum(str(k) in g['entries'] for g in gs) for k in (7, 6, 5, 4, 3)] + [pct(sum('5' in g['entries'] for g in gs), len(gs))])
table('reach_by_set', ['set', 'games', '<=7', '<=6', '<=5', '<=4', '<=3', 'share<=5'], rows)
# ---------- endings ----------
rows = []
for label, sel in [('all completed', done)] + [(f'reached <={k}', [g for g in done if str(k) in g['entries']]) for k in (7, 6, 5, 4, 3)] + \
        [('played-out sets, all', [g for g in done if g['played_out']]), ('never reached <=7', [g for g in done if '7' not in g['entries']])]:
    c = C(g['kind'] for g in sel)
    rows.append([label, len(sel)] + [f'{c[k]} ({pct(c[k], len(sel))})' for k in KINDS if k != 'unterminated'])
table('endings', ['games', 'n'] + [k for k in KINDS if k != 'unterminated'], rows)
# men on the board at the end of adjudicated games
rows = []
for kind in ('adj-resign', 'adj-draw'):
    sel = [g for g in done if g['kind'] == kind]
    c = C()
    for g in sel:
        m = g['end']['men']
        c['<=5' if m <= 5 else '6-7' if m <= 7 else '8-12' if m <= 12 else '>12'] += 1
    rows.append([kind, len(sel)] + [f'{c[k]} ({pct(c[k], len(sel))})' for k in ('<=5', '6-7', '8-12', '>12')])
table('adjudicated_men_at_end', ['ending', 'n', 'men<=5', 'men 6-7', 'men 8-12', 'men >12'], rows)
# ---------- signatures ----------
for k in (5, 6, 7):
    r = [g for g in games if str(k) in g['entries']]
    c = C(g['entries'][str(k)]['sig'] for g in r)
    rows, cum = [], 0
    for rank, (s, v) in enumerate(c.most_common(25), 1):
        cum += v
        rows.append([rank, s, v, pct(v, len(r)), pct(cum, len(r)), pct(v, N)])
    rows.append(['', f'distinct signatures at entry: {len(c)}', len(r), '100%', '', ''])
    table(f'signatures{k}', ['rank', 'signature', 'games', 'share_of_games_reaching', 'cumulative', 'share_of_all_games'], rows)
# ---------- coverage of moves ----------
el, ch, ms = C(), C(), C()
for g in games:
    if g['p']:
        el.update(g['p']['el']); ch.update(g['p']['checked']); ms.update(g['p']['missing'])
rows = [[m, el[m], ch.get(m, 0), el[m] - ch.get(m, 0), pct(ch.get(m, 0), el[m])] for m in ('3', '4', '5')]
rows.append(['total', sum(el.values()), sum(ch.values()), sum(ms.values()), pct(sum(ch.values()), sum(el.values()))])
table('move_coverage', ['men_before_move', 'table_eligible_moves', 'checked', 'need_missing_5man_table', 'checked_share'], rows)
table('missing_tables', ['signature', 'eligible_moves_not_checked'], ms.most_common(25))
# ---------- errors ----------
errors = []
for g in games:
    if not g['p']:
        continue
    es = g['p']['errors']
    for n, e in enumerate(es):
        e['g'] = g
        e['later'] = es[n + 1:]
        errors.append(e)
def etype(e):
    b, a = e['before'][0], e['after'][0]
    return {(1, 0): 'win->draw', (1, -1): 'win->loss', (0, -1): 'draw->loss'}[(b, a)]
def changed(e):
    g, R = e['g'], e['g']['R']
    if R is None:
        return 'unterminated game'
    m = 1 if e['mover_white'] else -1
    Rm, B, A = R * m, e['before'][0], e['after'][0]
    opp_later = [x for x in e['later'] if x['mover_white'] != e['mover_white']]
    if Rm >= B:
        if opp_later:
            return 'no: given back by the opponent'
        return {'adj-resign': 'no: adjudication awarded the mover no less than before the move',
                'adj-draw': 'no: adjudication'}.get(g['kind'], 'no: result not worse than before the move')
    if not e['later']:
        if Rm == A:
            return 'yes'
        return 'yes (and ' + g['kind'] + ' made the result differ from the position after the move)'
    return 'yes, shared with later errors'
for e in errors:
    e['type'] = etype(e)
    e['changed'] = changed(e)
    g = e['g']
    name = g['headers']['White' if e['mover_white'] else 'Black']
    opp = g['headers']['Black' if e['mover_white'] else 'White']
    e['mover_name'], e['mover_id'] = name, identity(g['file'], name)
    e['opp_name'], e['opp_id'] = opp, identity(g['file'], opp)
with open(f'{OUT}/errors.tsv', 'w') as fh:
    cols = ['error_no', 'game_id', 'set', 'file', 'game_index', 'round', 'ply_from_start', 'fullmove', 'fen', 'uci', 'san', 'halfmove_clock',
            'material', 'men', 'mover', 'mover_engine', 'opponent', 'opponent_engine', 'before', 'after', 'type', 'allowed_repetition',
            'game_result', 'game_ending', 'result_changed', 'mover_comment']
    fh.write('\t'.join(cols) + '\n')
    for i, e in enumerate(errors, 1):
        g = e['g']
        fh.write('\t'.join(str(x) for x in [i, g['short'], g['set'], g['file'], g['idx'], g['headers'].get('Round'), e['ply'], e['fullmove'],
                 e['fen'], e['uci'], e['san'], e['clock'], e['sig'], e['men'], e['mover_name'], e['mover_id'], e['opp_name'], e['opp_id'],
                 e['before'][0], e['after'][0], e['type'], int(e['allowed_repetition']), g['headers']['Result'], g['reason'],
                 e['changed'], e['comment'].replace('\t', ' ')]) + '\n')
# denominators: checked moves by signature and value before (1 = won for the mover, 0 = drawn, -1 = lost)
den = C()
for g in games:
    if g['p']:
        for k, v in g['p']['cls'].items():
            s, b, w = k.split('|')
            den[(s, b, int(w), g['set'], g['gi'])] += v
def dsum(filt):
    tot = C()
    for (s, b, w, st, gi), v in den.items():
        if filt(s, w, st, gi):
            tot[b] += v
    return tot
def rate_row(label, es, tot):
    n = sum(tot.values()); win = tot['1']; draw = tot['0']; risk = win + draw
    t = C(e['type'] for e in es)
    ge = len({e['g']['gi'] for e in es})
    return [label, n, risk, len(es), pct(len(es), n), pct(len(es), risk), f'{t["win->draw"] + t["win->loss"]}/{win} ({pct(t["win->draw"] + t["win->loss"], win)})',
            f'{t["draw->loss"]}/{draw} ({pct(t["draw->loss"], draw)})', t['win->loss'], ge]
H = ['group', 'checked_moves', 'moves_not_already_lost', 'errors', 'errors/checked', 'errors/not_lost', 'won_positions_spoiled',
     'drawn_positions_lost', 'of_which_win->loss', 'games_with_an_error']
men_of = lambda s: len(s) - 1
rows = [rate_row(f'{k} men', [e for e in errors if e['men'] == k], dsum(lambda s, w, st, gi, k=k: men_of(s) == k)) for k in (3, 4, 5)]
rows.append(rate_row('all', errors, dsum(lambda *a: True)))
table('errors_by_men', H, rows)
def cls_of(s):
    a, b = s.split('v')
    pcs = set(a[1:] + b[1:])
    if not a[1:] or not b[1:]:
        return 'bare king: pawn(s) only on the strong side' if pcs == {'P'} else 'bare king: with pieces'
    if pcs <= {'P'}:
        return 'pawn ending, both sides'
    if 'Q' in pcs:
        return 'queen on the board'
    if pcs <= {'R', 'P'}:
        return 'rook ending (R and P only)'
    if 'R' in pcs:
        return 'rook against or with minor'
    return 'minor pieces (and pawns)'
classes = sorted({cls_of(s) for (s, *_) in den})
rows = [rate_row(c, [e for e in errors if cls_of(e['sig']) == c], dsum(lambda s, w, st, gi, c=c: cls_of(s) == c)) for c in classes]
table('errors_by_class', H, rows)
sigs = C()
for (s, b, w, st, gi), v in den.items():
    sigs[s] += v
by = collections.defaultdict(list)
for e in errors:
    by[e['sig']].append(e)
tot_by_sig = collections.defaultdict(C)
for (s, b, w, st, gi), v in den.items():
    tot_by_sig[s][b] += v
entry_games = collections.defaultdict(set)
for g in games:
    if g['p']:
        for k in g['p']['cls']:
            entry_games[k.split('|')[0]].add(g['gi'])
rows = [rate_row(s, by[s], tot_by_sig[s]) + [len(entry_games[s])] for s in sorted(set(list(by)), key=lambda s: -len(by[s]))]
table('errors_by_signature', H + ['games_with_checked_moves'], rows)
rows = [rate_row(s, by[s], tot_by_sig[s]) + [len(entry_games[s])] for s, _ in sigs.most_common() if not by[s] and sigs[s] >= 200]
table('signatures_without_errors(>=200 moves)', H + ['games_with_checked_moves'], rows)
rows = []
for st in sets:
    rows.append(rate_row(st, [e for e in errors if e['g']['set'] == st], dsum(lambda s, w, x, gi, st=st: x == st)))
table('errors_by_set', H, rows)
# by engine build and evaluator of the mover
mid = {}
for g in games:
    for w, side in ((1, 'White'), (0, 'Black')):
        mid[(g['gi'], w)] = identity(g['file'], g['headers'][side])
tot_by_id = collections.defaultdict(C)
for (s, b, w, st, gi), v in den.items():
    tot_by_id[mid[(gi, w)]][b] += v
rows = [rate_row(i, [e for e in errors if e['mover_id'] == i], t) for i, t in sorted(tot_by_id.items(), key=lambda x: -sum(x[1].values()))]
table('errors_by_engine', H, rows)
def evalof(i):
    return 'NNUE Empyrean I' if 'Empyrean' in i else 'external' if i.startswith(('external', 'Stockfish')) else 'other/unknown' if 'not recorded' in i or 'of the time' in i else 'Classical'
tot_by_ev = collections.defaultdict(C)
for i, t in tot_by_id.items():
    tot_by_ev[evalof(i)].update(t)
rows = [rate_row(i, [e for e in errors if evalof(e['mover_id']) == i], t) for i, t in tot_by_ev.items()]
table('errors_by_evaluator', H, rows)
# evaluator by signature (per-move rates are only comparable within one signature)
rows = []
for s_ in ('KRPvKR', 'KQPvKQ', 'KPvK', 'KPvKP', 'KRvKN', 'KRvKB', 'KRBvKR', 'KRNvKR', 'KRvKR'):
    for ev in ('Classical', 'NNUE Empyrean I'):
        t, gm = C(), set()
        for (s, b, w, st, gi), v in den.items():
            if s == s_ and evalof(mid[(gi, w)]) == ev:
                t[b] += v; gm.add(gi)
        rows.append(rate_row(f'{s_} | {ev}', [e for e in errors if e['sig'] == s_ and evalof(e['mover_id']) == ev], t) + [len(gm)])
table('errors_by_evaluator_and_signature', H + ['games_with_checked_moves'], rows)
# same opponents, same conditions: Empyrean I run against the Classical run of the mate-verification campaign
def tcof(g):
    s = g['set']
    return 'time-odds (6+0.06 vs 60+0.6)' if s == 'time-odds' else '60+0.6' if s == 'ltc-475' else 'manual, 15 s/move' if s.startswith('manual') else 'unknown (fixture)' if s.startswith('fixture') else '5+0.05'
rows = [rate_row(t, [e for e in errors if tcof(e['g']) == t], dsum(lambda s, w, st, gi, t=t: tcof(games[gi]) == t)) for t in sorted({tcof(g) for g in games})]
table('errors_by_tc', H, rows)
# time-odds: by side of the odds (NEW 6+0.06, OLD 60+0.6)
rows = []
for nm, lab in (('NEW', 'NEW 6+0.06'), ('OLD', 'OLD 60+0.6')):
    t = C()
    for (s, b, w, st, gi), v in den.items():
        if st == 'time-odds' and games[gi]['headers']['White' if w else 'Black'] == nm:
            t[b] += v
    rows.append(rate_row(lab, [e for e in errors if e['g']['set'] == 'time-odds' and e['mover_name'] == nm], t))
table('errors_time_odds_side', H, rows)
table('error_types', ['type', 'errors', 'of_which_allowed_repetition'],
      [[t, sum(e['type'] == t for e in errors), sum(e['type'] == t and e['allowed_repetition'] for e in errors)] for t in ('win->draw', 'win->loss', 'draw->loss')])
ch_c = C(e['changed'] for e in errors)
table('errors_result_changed', ['result_changed_by_the_move', 'errors', 'share'], [[k, v, pct(v, len(errors))] for k, v in ch_c.most_common()])
rows = []
for k in (3, 4, 5):
    es = [e for e in errors if e['men'] == k]
    rows.append([k, len(es), sum(e['changed'].startswith('yes') for e in es), sum(e['changed'].startswith('no') for e in es), sum(e['changed'] == 'unterminated game' for e in es)])
table('errors_changed_by_men', ['men', 'errors', 'yes', 'no', 'unterminated'], rows)
# fifty-move clock at the error
c = C()
for e in errors:
    c['0-19' if e['clock'] < 20 else '20-59' if e['clock'] < 60 else '60-89' if e['clock'] < 90 else '90-99'] += 1
table('errors_clock', ['halfmove_clock_before_move', 'errors'], [[k, c[k]] for k in ('0-19', '20-59', '60-89', '90-99')])
# ---------- result against exact outcome at entry into coverage ----------
def entry_split(key, sel):
    rows = []
    c = C(); sub = C(); detail = []
    base = 0
    for g in sel:
        p = g['p']
        if not p or not p[key] or p[key]['W'] is None:
            continue
        e = p[key]
        if key == 'entry4' and e is None:
            continue
        E = e['W'][0]
        base += 1
        R = g['R']
        fin = p['final']
        F = fin['W'][0] if fin['W'] is not None else None
        errs = [x for x in p['errors'] if x['i'] >= e['i']]
        if R == E:
            c['result equals the exact outcome at entry'] += 1
            if errs:
                c['  of these: errors happened and were given back or offset'] += 1
            continue
        if F is None:
            k = 'unresolved (final position needs a missing table)'
        elif F == R:
            k = 'thrown by play'
        elif F == E:
            if g['kind'] == 'adj-draw':
                k = 'given by adjudication: won ending adjudicated a draw'
            elif g['kind'] == 'adj-resign':
                k = 'given by adjudication: drawn ending resigned' if E == 0 else 'given by adjudication: the winning side of the ending resigned'
            else:
                k = 'given by end assignment: ' + g['kind']
        else:
            k = 'mixed: play changed the outcome and the ending then differed again (' + g['kind'] + ')'
        c[k] += 1
        detail.append((g['short'], g['set'], e['sig'], E, F, R, g['reason'], k, e['fen']))
    diff = sum(v for k, v in c.items() if not k.startswith(('result equals', '  of')))
    rows = [['games with a known exact outcome at entry', base, '100%'],
            ['result equals it', c['result equals the exact outcome at entry'], pct(c['result equals the exact outcome at entry'], base)],
            ['  of these, errors happened and were offset', c['  of these: errors happened and were given back or offset'], pct(c['  of these: errors happened and were given back or offset'], base)],
            ['result differs', diff, pct(diff, base)]]
    for k, v in sorted(c.items(), key=lambda x: -x[1]):
        if not k.startswith(('result equals', '  of')):
            rows.append(['  ' + k, v, pct(v, base)])
    byent = C()
    for d in detail:
        byent[({1: 'White win', 0: 'draw', -1: 'Black win'}[d[3]] == 'draw' and 'entry drawn' or 'entry won', d[7])] += 1
    for k, v in sorted(byent.items()):
        rows.append([f'  [{k[0]}] {k[1]}', v, ''])
    return rows, detail
for key, name in (('entry', 'entry_first_probeable_le5'), ('entry4', 'entry_first_le4')):
    rows, detail = entry_split(key, done)
    table(name, ['case', 'games', 'share'], rows)
    with open(f'{OUT}/{name}_differing_games.tsv', 'w') as fh:
        fh.write('game\tset\tentry_sig\texact_at_entry_white\texact_final_white\tresult_white\treason\tcategory\tentry_fen\n')
        for d in detail:
            fh.write('\t'.join(str(x) for x in d) + '\n')
# unresolved games: reached the size but no position could be probed
rows = []
for k, key in (('5', 'entry'), ('4', 'entry4')):
    sel = [g for g in done if k in g['entries']]
    known = [g for g in sel if g['p'][key] and g['p'][key]['W'] is not None]
    atfirst = [g for g in known if g['p'][key]['ply'] == g['entries'][k]['ply']]
    rows.append([f'<={k}', len(sel), len(known), len(atfirst), len(sel) - len(known)])
table('entry_known', ['reached', 'completed_games', 'with_a_probeable_position', 'of_which_the_first_position_of_that_size',
                      'unresolved_no_probeable_position'], rows)
# conversion by entry signature (first probeable position)
rows = []
tot = C()
bysig = collections.defaultdict(C)
for g in done:
    p = g['p']
    if not p or not p['entry'] or p['entry']['W'] is None:
        continue
    E, R = p['entry']['W'][0], g['R']
    s = p['entry']['sig']
    for d in (bysig[s], tot):
        d['games'] += 1
        if E == 0:
            d['drawn'] += 1; d['held'] += R == 0
        else:
            d['won'] += 1; d['converted'] += R == E
for s, d in [('ALL', tot)] + sorted(bysig.items(), key=lambda x: -x[1]['games'])[:25]:
    rows.append([s, d['games'], d['won'], f"{d['converted']} ({pct(d['converted'], d['won'])})", d['drawn'], f"{d['held']} ({pct(d['held'], d['drawn'])})"])
table('conversion_by_entry_signature', ['entry_signature', 'games', 'entry_won', 'recorded_as_that_win', 'entry_drawn', 'recorded_as_draw'], rows)
# wrongly resigned drawn positions
c, d = C(), C()
for g in done:
    if g['kind'] == 'adj-resign' and g['p'] and g['p']['final']['W'] is not None:
        d[g['end']['sig']] += 1
        if g['p']['final']['W'][0] == 0:
            c[g['end']['sig']] += 1
table('drawn_positions_resigned_by_signature', ['final_signature', 'drawn_but_resigned', 'resignations_with_that_signature', 'share'],
      [[s, v, d[s], pct(v, d[s])] for s, v in c.most_common(12)])
yes = {e['g']['gi'] for e in errors if e['changed'].startswith('yes')}
table('games_with_result_changing_error', ['games_with_an_error', 'games_where_an_error_changed_the_recorded_result', 'completed_games_reaching<=5'],
      [[len({e['g']['gi'] for e in errors}), len(yes), sum('5' in g['entries'] for g in done)]])
# adjudicated games whose final position is inside coverage
rows = []
for kind in ('adj-draw', 'adj-resign'):
    for limit in (5, 4):
        sel = [g for g in done if g['kind'] == kind and g['p'] and g['p']['final']['W'] is not None and g['end']['men'] <= limit]
        total_in = [g for g in done if g['kind'] == kind and g['end']['men'] <= limit]
        c = C()
        for g in sel:
            F = g['p']['final']['W'][0]
            if kind == 'adj-draw':
                c['right (drawn)' if F == 0 else 'WRONG: position was won'] += 1
            else:
                c['right (the side awarded the game is winning)' if F == g['R'] else 'WRONG: position was drawn' if F == 0 else 'WRONG: the resigning side was winning'] += 1
        rows.append([kind, f'<={limit}', len(total_in), len(sel)] + ['; '.join(f'{k}: {v} ({pct(v, len(sel))})' for k, v in sorted(c.items()))])
table('adjudication_check', ['adjudication', 'men_at_end', 'games_ending_so', 'with_table', 'verdict'], rows)
# games with coverage and errors
rows = []
for k in (5, 4, 3):
    sel = [g for g in games if str(k) in g['entries']]
    with_e = [g for g in sel if g['p'] and any(e['men'] <= k for e in g['p']['errors'])]
    rows.append([f'<={k}', len(sel), len(with_e), pct(len(with_e), len(sel)), sum(1 for e in errors if e['men'] <= k)])
table('games_with_errors', ['reached', 'games', 'games_with_an_error_at_that_size', 'share', 'errors'], rows)
# KQ against rook or pawn, KPK, as in earlier studies
rows = []
for s in ('KQvKR', 'KQvKP', 'KPvK', 'KRvK', 'KQvK', 'KBNvK', 'KRvKR', 'KPvKP', 'KRPvKR', 'KPPvKP'):
    t = tot_by_sig[s]
    rows.append(rate_row(s, by[s], t) + [len(entry_games[s])])
table('selected_signatures', H + ['games_with_checked_moves'], rows)
# meta
reasons_mismatch = C()
for g in games:
    if g['kind'] == 'mate' and not g['end']['mate']:
        reasons_mismatch['mate reason without mate on board'] += 1
    if g['end']['mate'] and g['kind'] != 'mate':
        reasons_mismatch['mate on board, other reason ' + g['kind']] += 1
    if g['kind'] == 'repetition' and not g['end']['rep3']:
        reasons_mismatch['repetition reason without threefold'] += 1
    if g['kind'] == 'fifty' and g['end']['clock'] < 100:
        reasons_mismatch['fifty reason with clock<100'] += 1
    if g['kind'] == 'insufficient' and not g['end']['insufficient']:
        reasons_mismatch['insufficient reason, python-chess disagrees'] += 1
    if g['kind'] == 'stalemate' and not g['end']['stalemate']:
        reasons_mismatch['stalemate reason without stalemate'] += 1
    if g['kind'] == 'other':
        reasons_mismatch['other reason ' + repr(g['reason'])] += 1
meta = {'unique_games': N, 'completed': len(done), 'unterminated': N - len(done), 'tables5': tables5, 'errors': len(errors),
        'games_with_tail_le7': sum(g['p'] is not None for g in games), 'board_checks': dict(reasons_mismatch),
        'ended_by_rep': sum(bool(g['p'] and g['p']['ended_by_rep']) for g in games), 'rep_allowed': sum(bool(g['p'] and g['p']['rep_allowed']) for g in games)}
json.dump(meta, open(f'{OUT}/meta.json', 'w'), indent=1)
print(json.dumps(meta))
for k, v in out.items():
    print('\n=== ', k)
    print(v)
