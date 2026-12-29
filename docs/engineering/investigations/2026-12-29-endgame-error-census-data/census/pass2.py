#!/usr/bin/env python3
"""Pass 2: exact outcome (win/draw/loss under the fifty-move rule, real halfmove clock) before and after every move
made from a position with at most 5 men. Usage: pass2.py SHARD NSHARDS OUT.jsonl
Outcome of a position is an interval for the side to move: (lo, hi) with lo == hi when certain.
  mate = -1, stalemate / insufficient material / clock >= 100 = 0, |WDL| < 2 = 0 (cursed and blessed are draws),
  WDL = +-2 and clock 0 = +-1, otherwise |DTZ| + clock <= 99 -> +-1, >= 101 -> 0, == 100 -> one-ply minimax (DTZ rounding).
  A third repetition that ended a game is a draw, also for the position from which the last mover could force it.
"""
import chess, chess.syzygy, json, sys, os
TB34 = '@SHARED@/tb/men34'
shard, n, outp = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
tb = chess.syzygy.open_tablebase(TB34)
SEL = sys.argv[4]          # directory of symlinks to the 5-man tables used in this run
tb.add_directory(SEL)
names = sorted({f.split('.')[0] for f in os.listdir(SEL)})
cache = {}

def outcome(b):
    """returns (lo, hi, status) for side to move; status 'ok', 'amb', 'nodtz', or (None, None, 'missing')."""
    key = (b.board_fen(), b.turn, b.ep_square, b.halfmove_clock)
    r = cache.get(key)
    if r is None:
        r = cache[key] = _outcome(b)
    return r

def _outcome(b):
    if b.is_checkmate():
        return (-1, -1, 'ok')
    if b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock >= 100:
        return (0, 0, 'ok')
    try:
        w = tb.probe_wdl(b)
    except (KeyError, chess.syzygy.MissingTableError):
        return (None, None, 'missing')
    if abs(w) < 2:
        return (0, 0, 'ok')
    s = 1 if w > 0 else -1
    if b.halfmove_clock == 0:
        return (s, s, 'ok')
    try:
        d = abs(tb.probe_dtz(b))
    except (KeyError, chess.syzygy.MissingTableError):
        return (min(s, 0), max(s, 0), 'nodtz')
    t = d + b.halfmove_clock
    if t <= 99:
        return (s, s, 'ok')
    if t >= 101:
        return (0, 0, 'ok')
    # |DTZ| + clock == 100: the DTZ value may be one short. Resolve by one ply of minimax (recursing while ambiguous);
    # the clock rises with every non-zeroing move, so this ends.
    lo, hi = -1, -1
    for mv in list(b.legal_moves):
        b.push(mv)
        o = outcome(b)
        b.pop()
        if o[2] == 'missing':
            hi = 1
            continue
        lo, hi = max(lo, -o[1]), max(hi, -o[0])
        if lo == 1:
            break
    lo, hi = max(lo, min(s, 0)), min(hi, max(s, 0))
    return (lo, hi, 'ok' if lo == hi else 'amb')

def white(o, turn):
    lo, hi, st = o
    if st == 'missing':
        return None
    return (lo, hi) if turn else (-hi, -lo)

def sig(b):
    return chess.syzygy.normalize_tablename(chess.syzygy.calc_key(b))

with open('unique.jsonl') as fh, open(outp, 'w') as out:
    out.write(json.dumps({'tables5': names}) + '\n')
    for gi, line in enumerate(fh):
        if gi % n != shard:
            continue
        g = json.loads(line)
        if g['tail_fen'] is None:
            continue
        moves, comments = g['tail_moves'], g['tail_comments']
        result = g['headers'].get('Result')
        b = chess.Board(g['tail_fen'])
        pos = []   # per position: (men, W or None, status, fen, sig, clock, turn)
        def add():
            men = chess.popcount(b.occupied)
            if men <= 5 and not b.castling_rights:
                o = outcome(b)
                pos.append([men, white(o, b.turn), o[2], b.fen(), sig(b), b.halfmove_clock, b.turn, False])
            else:
                pos.append([men, None, 'out', b.fen() if men <= 7 else None, sig(b), b.halfmove_clock, b.turn, bool(b.castling_rights)])
        add()
        for u in moves:
            b.push_uci(u)
            add()
        # a third repetition that ended the game is a draw, whatever the tables say
        ended_by_rep = bool(moves) and result == '1/2-1/2' and b.is_repetition(3) and not b.is_checkmate()
        rep_allowed = False
        if ended_by_rep and pos[-1][2] != 'out':
            pos[-1][1], pos[-1][2] = (0, 0), 'ok'
            # the side that completed the repetition could force the draw from the previous position: if the tables
            # call that position lost for it, it is a draw in the game, and the error belongs to the move before
            p = pos[-2]
            if p[1] is not None:
                stm = p[1] if p[6] else (-p[1][1], -p[1][0])
                if stm[1] < 0:
                    p[1], p[2], rep_allowed = (0, 0), 'ok', True
        el = {}; checked = {}; missing = {}; errors = []; possible = []; improved = []; cls = {}
        for i, u in enumerate(moves):
            a, c = pos[i], pos[i + 1]
            if a[0] > 5 or a[2] == 'out':
                continue
            men = str(a[0]); el[men] = el.get(men, 0) + 1
            if a[1] is None or c[1] is None:
                missing[a[4]] = missing.get(a[4], 0) + 1
                continue
            mover_white = a[6]
            before = a[1] if mover_white else (-a[1][1], -a[1][0])
            after = c[1] if mover_white else (-c[1][1], -c[1][0])
            checked[men] = checked.get(men, 0) + 1
            ck = f"{a[4]}|{before[0] if before[0] == before[1] else 'a'}|{int(bool(mover_white))}"
            cls[ck] = cls.get(ck, 0) + 1
            rec = {'i': i, 'ply': g['tail_start'] + i, 'fen': a[3], 'uci': u, 'clock': a[5], 'sig': a[4], 'men': a[0],
                   'mover_white': mover_white, 'before': list(before), 'after': list(after),
                   'after_fen': c[3], 'after_sig': c[4], 'comment': comments[i], 'status': [a[2], c[2]],
                   'ends_game_by_rep': ended_by_rep and i == len(moves) - 1, 'is_last': i == len(moves) - 1}
            if after[1] < before[0]:
                rec['allowed_repetition'] = rep_allowed and i == len(moves) - 2
                x = chess.Board(a[3]); rec['san'] = x.san(chess.Move.from_uci(u))
                rec['fullmove'] = x.fullmove_number
                errors.append(rec)
            elif after[0] > before[1]:
                improved.append(rec)
            elif a[2] != 'ok' or c[2] != 'ok':
                if after[0] < before[1]:
                    possible.append(rec)
        first = next((i for i, p in enumerate(pos) if p[1] is not None), None)
        first4 = next((i for i, p in enumerate(pos) if p[1] is not None and p[0] <= 4), None)
        first5c = next((i for i, p in enumerate(pos) if p[0] <= 5), None)
        def pinfo(i):
            if i is None:
                return None
            p = pos[i]
            return {'i': i, 'ply': g['tail_start'] + i, 'W': p[1], 'sig': p[4], 'men': p[0], 'fen': p[3], 'status': p[2]}
        out.write(json.dumps({'gi': gi, 'el': el, 'cls': cls, 'checked': checked, 'missing': missing, 'errors': errors,
                              'possible': possible, 'improved': improved, 'ended_by_rep': ended_by_rep, 'rep_allowed': rep_allowed,
                              'entry': pinfo(first), 'entry4': pinfo(first4), 'first_le5': pinfo(first5c),
                              'final': pinfo(len(pos) - 1), 'W_seq_missing_after_entry':
                              first is not None and any(p[1] is None for p in pos[first:])}) + '\n')
