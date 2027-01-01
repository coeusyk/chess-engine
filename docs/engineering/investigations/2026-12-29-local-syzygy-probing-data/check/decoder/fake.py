"""Own constant tables for a material with a pawn on each side, and positions whose only legal moves are en passant."""
import os, random, sys
import chess

CODE = dict(P=1, N=2, B=3, R=4, Q=5, K=6)

def table(name, stored, dtz):
    w, b = name.split("v")
    pieces = [1, 9] + [CODE[c] for c in w if c != "P"] + [CODE[c] + 8 for c in b if c != "P"]
    out = bytearray((0xa50c66d7 if dtz else 0x5d23e871).to_bytes(4, "little"))
    out.append(2 if dtz else 3)
    for f in range(4):
        out += bytes([0x00, 0x11]) + bytes(p | p << 4 for p in pieces)
    if len(out) & 1:
        out.append(0)
    for f in range(4 if dtz else 8):
        out += bytes([0x80, 0 if dtz else stored])
    while len(out) % 64:
        out.append(0)
    out += bytes(16)
    return bytes(out)

for stored in range(5):
    d = "fake%d" % stored
    os.makedirs(d, exist_ok=True)
    for name in ("KRPvKP", "KBPvKP", "KNPvKP"):
        open(os.path.join(d, name + ".rtbw"), "wb").write(table(name, stored, False))
        open(os.path.join(d, name + ".rtbz"), "wb").write(table(name, stored, True))

rng = random.Random(int(sys.argv[1]))
found = {}
out = open("onlyep.txt", "w")
for extra, name in ((chess.ROOK, "KRPvKP"), (chess.BISHOP, "KBPvKP"), (chess.KNIGHT, "KNPvKP")):
    seen = set()
    tries = 0
    n = nocheck = 0
    while tries < 1500000 and n < 150:
        tries += 1
        f = rng.randrange(8)
        g = rng.choice([x for x in (f - 1, f + 1) if 0 <= x < 8])
        their, mine = chess.square(f, 4), chess.square(g, 4)
        behind, frm = chess.square(f, 5), chess.square(f, 6)
        if rng.random() < 0.5:
            r4 = [chess.square(c, 3) for c in (f - 1, f + 1) if 0 <= c < 8]
            wk = rng.choice(r4)
        else:
            wk = rng.choice([q for q in range(64) if q % 8 in (0, 7) or q // 8 in (0, 7)])
        bk = rng.choice([q for q in range(64) if chess.square_distance(q, wk) == 2])
        x = rng.choice([q for q in range(64) if chess.square_distance(q, wk) <= 2]) if rng.random() < 0.7 else rng.randrange(64)
        if len({their, mine, wk, bk, x}) < 5 or {wk, bk, x} & {behind, frm} or chess.square_distance(wk, bk) < 2:
            continue
        b = chess.Board(None)
        b.set_piece_at(their, chess.Piece(chess.PAWN, False))
        b.set_piece_at(mine, chess.Piece(chess.PAWN, True))
        b.set_piece_at(wk, chess.Piece(chess.KING, True))
        b.set_piece_at(bk, chess.Piece(chess.KING, False))
        b.set_piece_at(x, chess.Piece(extra, True))
        b.turn = True
        b.ep_square = behind
        it = b.generate_legal_moves()
        first = next(it, None)
        if first is None or not b.is_en_passant(first):
            continue
        if not b.is_valid() or any(not b.is_en_passant(m) for m in b.legal_moves):
            continue
        key = b.fen(en_passant="fen")
        if key in seen:
            continue
        seen.add(key)
        n += 1
        nocheck += not b.is_check()
        for y in (b, b.mirror()):
            out.write(y.fen(en_passant="fen") + "|onlyep|" + name + "\n")
    print(name, "positions", n, "not in check", nocheck, "tries", tries, file=sys.stderr)
