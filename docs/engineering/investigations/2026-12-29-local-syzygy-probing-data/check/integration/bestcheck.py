# usage: bestcheck.py JSONL : does bestmove keep the 50-move result (python-chess truth, all tables)
import sys, json, chess, chess.syzygy, collections
S = '@SHARED@/tb'
tb = chess.syzygy.Tablebase(); tb.add_directory(S + '/men34'); tb.add_directory(S + '/men5')
def value(board):
    """result for side to move with the clock: 1 win, 0 draw, -1 loss"""
    if board.is_checkmate(): return -1
    if board.halfmove_clock >= 100 or board.is_stalemate() or board.is_insufficient_material(): return 0
    w = tb.probe_wdl(board)
    if w == 0 or abs(w) == 1: return 0
    z = tb.probe_dtz(board)
    if abs(z) + board.halfmove_clock > 100: return 0
    return 1 if w > 0 else -1
st = collections.Counter()
for line in open(sys.argv[1]):
    r = json.loads(line); board = chess.Board(r['fen'])
    try:
        before = value(board)
        mv = chess.Move.from_uci(r['best'])
        zeroing = board.is_zeroing(mv)
        board.push(mv)
        after = -value(board)
    except KeyError:
        st['missing'] += 1; continue
    st[(before, after)] += 1
    if after < before:
        st['bad'] += 1
        if st['bad'] <= 15: print('BAD', r['fen'], r['best'], before, after, 'zeroing', zeroing)
    tbc = [v for d, k, v, pv in r['infos'] if k == 'cp' and abs(v) >= 99616]
    if tbc: st['tbscore'] += 1
print(dict(st))
