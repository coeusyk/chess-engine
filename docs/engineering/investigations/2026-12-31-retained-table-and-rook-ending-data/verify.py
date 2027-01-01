"""Independent check of the training data report: own reader of the 32 byte records (occupancy u64, 16 bytes of piece nibbles, score i16, ...),
one block in ten of the file. KRBvKR and KQvKR only: counts, and the score of exact draws and of exact wins and losses."""
import collections
import json
import statistics as st

import chess
import chess.syzygy
import numpy as np

F = "../../../successor/slice2/base/train.bf"
DT = np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("score", "<i2"), ("result", "u1"), ("ksq", "u1"), ("opp", "u1"), ("extra", "u1", 3)])
assert DT.itemsize == 32
data = np.memmap(F, DT, "r")
tb = chess.syzygy.open_tablebase("../../tables")
BLOCK, want = 1 << 20, {"KRBvKR": ("BR", "R"), "KQvKR": ("Q", "R")}
seen, rows = 0, collections.defaultdict(list)
for start in range(0, len(data), BLOCK * 10):
    b = data[start:start + BLOCK]
    seen += len(b)
    n = np.bitwise_count(b["occ"])
    for r in b[(n == 4) | (n == 5)]:
        occ, squares = int(r["occ"]), []
        while occ:
            squares.append((occ & -occ).bit_length() - 1)
            occ &= occ - 1
        side = {0: [], 1: []}
        board = chess.Board(None)
        for i, sq in enumerate(squares):
            p = int(r["pcs"][i // 2]) >> (4 * (i & 1)) & 15
            piece, colour = p & 7, p >> 3
            side[colour].append("PNBRQK"[piece])
            board.set_piece_at(sq, chess.Piece(piece + 1, colour == 0))  # colour 0 is the side to move, shown as White
        us, them = ("".join(sorted(x for x in side[c] if x != "K")) for c in (0, 1))
        for name, (a, z) in want.items():
            if (us, them) in ((a, z), (z, a)):
                assert board.is_valid(), board.fen()
                rows[name].append((int(r["score"]), tb.probe_wdl(board), tb.probe_dtz(board), us == a))
out = {"records_read": seen, "of": len(data)}
for name, v in rows.items():
    draws, sharp = [abs(s) for s, w, _, _ in v if w == 0], [(s if w > 0 else -s) for s, w, _, _ in v if abs(w) == 2]
    out[name] = {"found": len(v), "estimate_whole_file": round(len(v) * len(data) / seen), "draws": len(draws), "draws_above_100": sum(d > 100 for d in draws),
                 "decisive": len(sharp), "decisive_below_100_for_winner": sum(s < 100 for s in sharp), "median_for_winner": st.median(sharp) if sharp else None,
                 "lost_for_rook_side_to_move": sum(w == -2 for _, w, _, strong in v if not strong)}
print(json.dumps(out, indent=1))
