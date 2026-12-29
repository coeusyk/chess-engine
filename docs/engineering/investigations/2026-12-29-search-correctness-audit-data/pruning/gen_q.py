import chess, random, sys
random.seed(21)
out = []
while len(out) < 3000:
    b = chess.Board()
    for i in range(random.randint(6, 40)):
        ms = list(b.legal_moves)
        if not ms: break
        # avoid hanging material: prefer moves that do not lose material at once, so positions stay sensible
        w = []
        for m in ms:
            pt = b.piece_type_at(m.from_square)
            x = 1.0
            if pt == chess.QUEEN: x = 2.5
            if pt in (chess.KNIGHT, chess.BISHOP): x = 2.0
            if pt == chess.PAWN: x = 1.5
            if pt == chess.KING: x = 0.2
            if b.is_capture(m): x *= 1.5
            if b.is_attacked_by(not b.turn, m.to_square) and not b.is_capture(m): x *= 0.15
            w.append(x)
        b.push(random.choices(ms, w)[0])
    if b.is_game_over() or not b.pieces(chess.QUEEN, True) or not b.pieces(chess.QUEEN, False) or b.is_check():
        continue
    # a side to move queen that can move to a square where the enemy queen takes it and it is defended (trade offer)
    ok = False
    for m in b.legal_moves:
        if b.piece_type_at(m.from_square) == chess.QUEEN and not b.is_capture(m):
            b.push(m)
            opp = [r for r in b.legal_moves if r.to_square == m.to_square and b.piece_type_at(r.from_square) == chess.QUEEN]
            if opp:
                b.push(opp[0])
                if any(x.to_square == m.to_square for x in b.legal_moves):
                    ok = True
                b.pop()
            b.pop()
        if ok: break
    if ok:
        out.append(b.fen())
with open(sys.argv[1], 'w') as f:
    for x in out:
        f.write('q\t' + x + '\t' + x + '\n')
print(len(out))
