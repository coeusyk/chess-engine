"""Forced en passant has no 3 or 4 man case, so: two constant WDL tables (KRPvKP draw, KRvKP win for the side to
move) read by both python-chess and Java. Writes the tables and FEN|wdl|dtz for ep positions of both colors."""
import random, struct, sys, chess, chess.syzygy
folder, out = sys.argv[1], sys.argv[2]

def constant_table(name, wdl, pieces):
    both = pieces[1] & 7 == 1
    data = bytearray(struct.pack("<IB", 0x5d23e871, 3))
    for _ in range(4):
        data.append(0)
        if both: data.append(0x11)
        data += bytes(p | p << 4 for p in pieces)
    if len(data) % 2: data.append(0)
    data += bytes([0x80, wdl + 2]) * 8
    with open(f"{folder}/{name}.rtbw", "wb") as fh:
        fh.write(data.ljust(80, b"\0"))

constant_table("KRPvKP", 0, [1, 9, 6, 4, 14])
constant_table("KRvKP", 2, [9, 6, 4, 14])
tb = chess.syzygy.Tablebase(); tb.add_directory(folder)
rng = random.Random(3); lines = {}; forced = 0
while forced < 40 or len(lines) < 3000:
    stm_black = rng.random() < .5
    flip = rng.random() < .5   # which colour owns the rook
    pawn = chess.square(rng.randrange(8), 3 if stm_black else 4)
    f = chess.square_file(pawn) + rng.choice([-1, 1])
    if not 0 <= f < 8: continue
    other = chess.square(f, chess.square_rank(pawn))
    stm = not stm_black
    k1, r, k2 = rng.sample(range(64), 3)
    if len({pawn, other, k1, r, k2}) != 5: continue
    rook_side = chess.WHITE ^ flip
    b = chess.Board(None)
    b.turn = stm
    # "pawn" just advanced two squares, "other" can take it
    b.set_piece_at(pawn, chess.Piece(chess.PAWN, not stm))
    b.set_piece_at(other, chess.Piece(chess.PAWN, stm))
    b.set_piece_at(k1, chess.Piece(chess.KING, rook_side))
    b.set_piece_at(r, chess.Piece(chess.ROOK, rook_side))
    b.set_piece_at(k2, chess.Piece(chess.KING, not rook_side))
    step = 8 if stm == chess.BLACK else -8
    if b.piece_at(pawn - step) or b.piece_at(pawn - 2 * step): continue
    b.ep_square = pawn - step
    if not b.is_valid() or not b.has_legal_en_passant(): continue
    only = all(b.is_en_passant(m) for m in b.legal_moves)
    if not only and len(lines) >= 3000: continue
    try:
        w = tb.probe_wdl(b)
    except chess.syzygy.MissingTableError:
        continue
    try:
        z = tb.probe_dtz(b)
    except chess.syzygy.MissingTableError:
        z = "-"
    line = f"{b.fen()}|{w}|{z}"
    if line not in lines:
        lines[line] = only; forced += only
with open(out, "w") as fh:
    fh.write("".join(l + "\n" for l in lines))
import collections
c = collections.Counter((only, l.split("|")[1], l.split("|")[2] == "-") for l, only in lines.items())
print("rows", len(lines), "forced", forced, sorted(c.items()))
