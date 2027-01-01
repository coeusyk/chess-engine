"""Exact outcomes under the fifty-move rule, the same rule as the census (pass2.py): interval (lo, hi) for the side to move.
Tables: all 3/4-man plus every 5-man table present at run time (names in TABLES5)."""
import chess, chess.syzygy, os
TB34 = '@SHARED@/tb/men34'
TB5 = '@SHARED@/tb/men5'
tb = chess.syzygy.open_tablebase(TB34)
tb.add_directory(TB5)
TABLES5 = sorted({f.split('.')[0] for f in os.listdir(TB5) if f.endswith('.rtbw')})
cache = {}

def outcome(b):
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
    lo, hi = -1, -1
    for mv in list(b.legal_moves):
        b.push(mv); o = outcome(b); b.pop()
        if o[2] == 'missing':
            hi = 1; continue
        lo, hi = max(lo, -o[1]), max(hi, -o[0])
        if lo == 1:
            break
    lo, hi = max(lo, min(s, 0)), min(hi, max(s, 0))
    return (lo, hi, 'ok' if lo == hi else 'amb')

def dtz(b):
    try:
        return tb.probe_dtz(b)
    except (KeyError, chess.syzygy.MissingTableError):
        return None

def analyse(b, before_w):
    """For the position b (with history) whose exact value for the mover is before_w: the keeping moves, and which of them make DTZ progress (won only)."""
    keep, progress, legal, unknown = [], [], [], []
    child = {}
    d0 = dtz(b)
    for mv in list(b.legal_moves):
        u = mv.uci(); legal.append(u)
        zeroing = b.is_zeroing(mv)
        b.push(mv)
        o = outcome(b)
        if b.is_repetition(3) and not b.is_checkmate():
            o = (0, 0, 'ok')
        mate = b.is_checkmate()
        if before_w == 1 and not mate and o[2] != 'missing':
            # the defender may complete a third repetition at once: then the move does not keep the win
            for r in list(b.legal_moves):
                b.push(r); rep = b.is_repetition(3) and not b.is_checkmate(); b.pop()
                if rep:
                    o = (0, 0, 'ok'); break
        d1 = None if (mate or o[2] == 'missing') else dtz(b)
        b.pop()
        if o[2] == 'missing':
            unknown.append(u); continue
        mine_lo = -o[1]
        if mine_lo >= before_w:
            keep.append(u)
            child[u] = (mate or zeroing, None if d1 is None else abs(d1))
    if before_w == 1:
        # progress: a mate or zeroing move, a lower DTZ than the position's, or the lowest DTZ among the keeping moves (DTZ rounding)
        best = min((v[1] for v in child.values() if v[1] is not None), default=None)
        progress = [u for u, (z, d1) in child.items() if z or (d1 is not None and ((d0 is not None and d1 < abs(d0)) or d1 == best))]
    return {'keep': keep, 'progress': progress, 'legal': len(legal), 'unknown': unknown, 'dtz': d0}
