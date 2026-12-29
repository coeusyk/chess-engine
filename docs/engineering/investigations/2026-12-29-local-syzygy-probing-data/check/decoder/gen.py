"""Own seeded sampler. usage: gen.py SEED OUT PERTABLE DIR... ; writes FEN|tag lines."""
import os, random, sys
import chess

seed, out, per, dirs = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4:]
rng = random.Random(seed)
names = set()
for d in dirs:
    fs = set(os.listdir(d))
    for f in fs:
        if f.endswith(".rtbw") and f[:-1] + "z" in fs:
            names.add(f[:-5])
types = dict(P=chess.PAWN, N=chess.KNIGHT, B=chess.BISHOP, R=chess.ROOK, Q=chess.QUEEN, K=chess.KING)

def build(white, black, swap, stm, pawn7=False):
    pieces = [(chess.Piece(types[c], True)) for c in white] + [(chess.Piece(types[c], False)) for c in black]
    used = set()
    b = chess.Board(None)
    for p in pieces:
        while True:
            if p.piece_type == chess.PAWN:
                if pawn7 and rng.random() < 0.8:
                    r = 6 if p.color else 1
                else:
                    r = rng.randrange(1, 7)
                s = chess.square(rng.randrange(8), r)
            else:
                s = rng.randrange(64)
            if s not in used:
                break
        used.add(s)
        b.set_piece_at(s, p)
    if swap:
        b = b.mirror()
    b.turn = stm
    return b

with open(out, "w") as o:
    for name in sorted(names):
        white, black = name.split("v")
        hasp = "P" in name
        counts = dict(rand=0, check=0, stale=0, mate=0, p7=0)
        want = dict(rand=per, check=per // 4, stale=40, mate=60, p7=(per // 3 if hasp else 0))
        tries = 0
        while tries < per * 60 and any(counts[k] < want[k] for k in want):
            tries += 1
            p7 = hasp and counts["p7"] < want["p7"] and tries % 2 == 0
            b = build(white, black, rng.random() < 0.5, rng.random() < 0.5, p7)
            if not b.is_valid():
                continue
            tag = None
            if counts["rand"] < want["rand"] and not p7:
                tag = "rand"
            elif p7:
                tag = "p7"
            elif b.is_check():
                if counts["mate"] < want["mate"] and b.is_checkmate():
                    tag = "mate"
                elif counts["check"] < want["check"]:
                    tag = "check"
            elif counts["stale"] < want["stale"] and b.is_stalemate():
                tag = "stale"
            if tag:
                counts[tag] += 1
                o.write(b.fen() + "|" + tag + "|" + name + "\n")
    # en passant for every table with pawns on both sides
    for name in sorted(names):
        white, black = name.split("v")
        if "P" not in white or "P" not in black:
            continue
        n = 0
        while n < 20000:
            us = rng.random() < 0.5            # side to move
            f = rng.randrange(8)
            g = rng.choice([x for x in (f - 1, f + 1) if 0 <= x < 8])
            their_sq = chess.square(f, 4 if us else 3)
            my_sq = chess.square(g, 4 if us else 3)
            behind = [chess.square(f, 5 if us else 2), chess.square(f, 6 if us else 1)]
            b = chess.Board(None)
            b.set_piece_at(their_sq, chess.Piece(chess.PAWN, not us))
            b.set_piece_at(my_sq, chess.Piece(chess.PAWN, us))
            rest = list(white) + [c.lower() for c in black]
            rest.remove("P"); rest.remove("p")
            swap = rng.random() < 0.5
            ok = True
            for c in rest:
                col = c.isupper() ^ swap
                for _ in range(200):
                    s = chess.square(rng.randrange(8), rng.randrange(1, 7)) if c.upper() == "P" else rng.randrange(64)
                    if b.piece_at(s) is None and s not in behind:
                        break
                else:
                    ok = False
                    break
                b.set_piece_at(s, chess.Piece(types[c.upper()], col))
            if not ok:
                continue
            b.turn = us
            b.ep_square = behind[0]
            if not b.is_valid() or not b.has_legal_en_passant():
                continue
            n += 1
            o.write(b.fen(en_passant="fen") + "|ep|" + name + "\n")
print("tables", len(names), file=sys.stderr)
