# usage: gen.py SEED N MODE OUT   (MODE: five = 5-man roots from men5 tables; six = 6-man; seven = 7-man)
import sys, random, chess, chess.syzygy, os
seed, n, mode, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
S = '@SHARED@/tb'
tb = chess.syzygy.Tablebase(); tb.add_directory(S + '/men34'); tb.add_directory(S + '/men5')
names = sorted(f[:-5] for f in os.listdir(S + '/men5') if f.endswith('.rtbw') and os.path.exists(S + '/men5/' + f[:-5] + '.rtbz'))
rng = random.Random(seed)
def place(a, b, flip):
    board = chess.Board(None)
    sq = rng.sample(range(64), len(a) + len(b)); i = 0
    for side, part in ((chess.WHITE, a), (chess.BLACK, b)):
        for ch in part:
            pt = chess.PIECE_SYMBOLS.index(ch.lower())
            if pt == chess.PAWN and chess.square_rank(sq[i]) in (0, 7): return None
            board.set_piece_at(sq[i], chess.Piece(pt, side ^ flip)); i += 1
    board.turn = rng.random() < .5
    return board
def extra():
    return rng.choice('PPPNBRQ')
rows = []
while len(rows) < n:
    name = rng.choice(names); a, b = name.split('v')
    if mode in ('six', 'seven'):
        k = 1 if mode == 'six' else 2
        for _ in range(k):
            if rng.random() < .5: a += extra()
            else: b += extra()
    board = place(a, b, rng.random() < .5)
    if board is None or not board.is_valid(): continue
    if not any(board.is_capture(m) for m in board.legal_moves): continue
    board.halfmove_clock = rng.choice([0, 0, 0, 1, 50, 80, 90, 95, 98])
    if mode == 'five':
        try: w = tb.probe_wdl(board); z = tb.probe_dtz(board)
        except KeyError: continue
    else:
        w = z = 'na'
    rows.append(f'{board.fen()}|{w}|{z}|{name}')
open(out, 'w').write('\n'.join(rows) + '\n')
