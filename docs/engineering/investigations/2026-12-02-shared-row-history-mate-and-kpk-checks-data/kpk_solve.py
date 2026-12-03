"""Exact king and pawn against king solver (white pawn, no en passant possible), independent of the engine.

Squares are 0..63 with a1 = 0, h1 = 7, a8 = 56. A state is (white king, black king, pawn, side to move). Underpromotion is modelled:
a promotion is winning if some promotion to a queen or rook is not captured at once and does not stalemate black (a bishop or knight
promotion gives an insufficient-material draw). The win set is the least fixed point: white to move wins if some move reaches a win,
black to move wins if it is checkmated (never happens here, see below) or every legal move reaches a win, and a black capture of the pawn is a draw.
The only mate black can suffer is after a promotion, which is handled at the promotion step. Usage: python kpk_solve.py [FEN ...]"""
import sys

K = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def adj(a, b):
    return a != b and abs(a % 8 - b % 8) <= 1 and abs(a // 8 - b // 8) <= 1


def king_moves(s):
    r, f = divmod(s, 8)
    for dr, df in K:
        if 0 <= r + dr < 8 and 0 <= f + df < 8:
            yield (r + dr) * 8 + f + df


def pawn_attacks(p):
    """Squares a white pawn on p attacks."""
    r, f = divmod(p, 8)
    return [(r + 1) * 8 + f + d for d in (-1, 1) if 0 <= f + d < 8 and r + 1 < 8]


def black_legal(wk, bk, p):
    """Legal black king moves; a capture of the pawn is flagged by landing on p (legal only if the white king does not guard p)."""
    att = set(pawn_attacks(p))
    out = []
    for t in king_moves(bk):
        if adj(t, wk) or t == wk or t in att:
            continue
        if t == p and adj(p, wk):
            continue
        out.append(t)
    return out


def promo_result(wk, bk, p):
    """True when white wins by promoting the pawn on p (p on rank 7) to a queen or rook."""
    sq = p + 8
    if sq == wk or sq == bk:
        return False
    for piece in ("Q", "R"):
        # black to move with the new piece on sq
        moves = []
        for t in king_moves(bk):
            if t == wk or adj(t, wk):
                continue
            if t == sq:
                if not adj(sq, wk):
                    moves.append(t)  # captures the piece safely: draw for black
                continue
            if attacked_by_piece(piece, sq, t, wk, bk):
                continue
            moves.append(t)
        in_check = attacked_by_piece(piece, sq, bk, wk, bk)
        captured = any(t == sq for t in moves)
        if captured:
            continue
        if moves:
            return True  # not captured, black has a move, queen or rook ending is a win
        if in_check:
            return True  # checkmate
        # stalemate: try the other piece
    return False


def attacked_by_piece(piece, sq, target, wk, bk):
    """Does a white queen or rook on sq attack target, with the two kings as blockers (bk is ignored when it is the target)?"""
    r0, f0, r1, f1 = sq // 8, sq % 8, target // 8, target % 8
    dr, df = r1 - r0, f1 - f0
    if dr == 0 and df == 0:
        return False
    straight = dr == 0 or df == 0
    diag = abs(dr) == abs(df)
    if not (straight or (piece == "Q" and diag)):
        return False
    sr = (dr > 0) - (dr < 0)
    sf = (df > 0) - (df < 0)
    r, f = r0 + sr, f0 + sf
    while (r, f) != (r1, f1):
        s = r * 8 + f
        if s == wk or s == bk:
            return False
        r, f = r + sr, f + sf
    return True


def build():
    states = {}
    idx = 0
    order = []
    for p in range(8, 56):
        for wk in range(64):
            if wk == p:
                continue
            for bk in range(64):
                if bk == p or bk == wk or adj(wk, bk):
                    continue
                for stm in (0, 1):  # 0 white to move, 1 black to move
                    if stm == 1 and p in pawn_attacks(p) and False:
                        continue
                    # black to move and in check from the pawn is legal; white to move with black in check from the pawn is illegal
                    if stm == 0 and bk in pawn_attacks(p):
                        continue
                    states[(wk, bk, p, stm)] = idx
                    order.append((wk, bk, p, stm))
                    idx += 1
    return states, order


def solve():
    states, order = build()
    n = len(order)
    succ = [None] * n
    immediate = [False] * n  # white wins at once by promotion
    for i, (wk, bk, p, stm) in enumerate(order):
        if stm == 0:
            nxt = []
            if p // 8 == 6:
                immediate[i] = promo_result(wk, bk, p)
            # pawn pushes
            if p // 8 < 6:
                one = p + 8
                if one != wk and one != bk:
                    s = (wk, bk, one, 1)
                    if s in states:
                        nxt.append(states[s])
                    if p // 8 == 1:
                        two = p + 16
                        if two != wk and two != bk:
                            s = (wk, bk, two, 1)
                            if s in states:
                                nxt.append(states[s])
            for t in king_moves(wk):
                if t == bk or adj(t, bk) or t == p:
                    continue
                s = (t, bk, p, 1)
                if s in states:
                    nxt.append(states[s])
            succ[i] = nxt
        else:
            nxt = []
            draw = False
            for t in black_legal(wk, bk, p):
                if t == p:
                    draw = True
                    break
                s = (wk, t, p, 0)
                if s in states:
                    nxt.append(states[s])
                else:
                    draw = True  # defensive: should not happen
                    break
            if draw:
                succ[i] = None
            elif not nxt:
                succ[i] = []  # no legal move: stalemate unless in check, but a pawn check with no move is mate
                if bk in pawn_attacks(p):
                    succ[i] = "mate"
            else:
                succ[i] = nxt
    win = [False] * n
    dist = [0] * n
    for i, (wk, bk, p, stm) in enumerate(order):
        if stm == 1 and succ[i] == "mate":
            win[i] = True
    ply = 0
    changed = True
    while changed:
        changed = False
        ply += 1
        new = []
        for i, (wk, bk, p, stm) in enumerate(order):
            if win[i]:
                continue
            if stm == 0:
                if immediate[i] or any(win[j] for j in succ[i]):
                    new.append(i)
            else:
                s = succ[i]
                if s is not None and s != "mate" and s != [] and all(win[j] for j in s):
                    new.append(i)
        for i in new:
            win[i] = True
            dist[i] = ply
            changed = True
    return states, order, succ, win, dist, immediate


def sq(name):
    return (int(name[1]) - 1) * 8 + "abcdefgh".index(name[0])


def name(s):
    return "abcdefgh"[s % 8] + str(s // 8 + 1)


if __name__ == "__main__":
    states, order, succ, win, dist, immediate = solve()
    total = sum(1 for i, o in enumerate(order) if o[3] == 0 and win[i])
    print(f"states {len(order)}, white-to-move wins {total}")
    for fen in sys.argv[1:] or ["4k3/8/8/8/8/8/4P3/4K3 w - - 5 39"]:
        board = fen.split()[0].split("/")
        wk = bk = p = None
        for rank, row in zip(range(7, -1, -1), board):
            f = 0
            for ch in row:
                if ch.isdigit():
                    f += int(ch)
                else:
                    s = rank * 8 + f
                    if ch == "K": wk = s
                    elif ch == "k": bk = s
                    elif ch == "P": p = s
                    f += 1
        key = (wk, bk, p, 0)
        i = states[key]
        print(f"\n{fen}\nwhite to move: {'WIN' if win[i] else 'DRAW'}" + (f" (plies to promotion or conclusion: {dist[i]})" if win[i] else ""))
        # each legal white move
        wkn, bkn = wk, bk
        mv = []
        if p // 8 < 6 and p + 8 not in (wk, bk):
            mv.append(("pawn " + name(p) + name(p + 8), (wk, bk, p + 8, 1)))
            if p // 8 == 1 and p + 16 not in (wk, bk):
                mv.append(("pawn " + name(p) + name(p + 16), (wk, bk, p + 16, 1)))
        for t in king_moves(wk):
            if t == bk or adj(t, bk) or t == p:
                continue
            mv.append(("king " + name(wk) + name(t), (t, bk, p, 1)))
        for label, s in sorted(mv):
            j = states.get(s)
            print(f"  {label}: {'keeps the win' if j is not None and win[j] else 'DRAWS'}" + (f" (black to move, {dist[j]} plies)" if j is not None and win[j] else ""))
