"""Leorik's own formula on Leorik's own file, in Leorik's square numbering. Usage: reference.py NET FENS VEX_SCORES"""
import sys

import numpy as np

H = 256
v = np.frombuffer(open(sys.argv[1], "rb").read(), dtype="<i2", count=768 * H + 3 * H + 1).astype(np.int64)
ft, bias, out, ob = v[: 768 * H].reshape(768, H), v[768 * H: 769 * H], v[769 * H: 771 * H], int(v[-1])


def evaluate(fen):
    board, stm = fen.split()[:2]
    white, black = bias.copy(), bias.copy()
    for r, row in enumerate(board.split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
                continue
            sq = (7 - r) * 8 + f
            t, is_white = "pnbrqk".index(c.lower()), c.isupper()
            white += ft[(0 if is_white else 384) + t * 64 + sq]
            black += ft[(384 if is_white else 0) + t * 64 + (sq ^ 56)]
            f += 1
    us, them = (white, black) if stm == "w" else (black, white)
    s = int(np.clip(us, 0, 255) @ out[:H] + np.clip(them, 0, 255) @ out[H:]) + ob
    return int(s * 400 / (255 * 64))


fens = [l.rstrip("\n") for l in open(sys.argv[2])]
rows = [tuple(map(int, l.split("\t"))) for l in open(sys.argv[3])]
d = [abs(evaluate(fens[i]) - s) for i, s in rows]
print("positions", len(d), "exact", sum(x == 0 for x in d), "max abs diff", max(d))
