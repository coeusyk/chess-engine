#!/usr/bin/env python3
"""Evaluate static networkScore at the recorded H5 diagnostic cut nodes of mates-60, src-3, and mates-438."""
import json
import pathlib
import sys
import numpy as np

H, N = 256, 768 * 256 + 256 + 512 + 1
PT_IDX = {"P": 0, "N": 1, "B": 2, "R": 3, "Q": 4, "K": 5}

def eval_quant_fen(q: np.ndarray, fen: str, scale: int) -> int:
    ft = q[: 768 * H].reshape(768, H)
    bias = q[768 * H: 769 * H]
    out = q[769 * H: 771 * H]
    ob = int(q[-1])
    board, stm = fen.split()[:2]
    white, black = bias.copy(), bias.copy()
    for r, row in enumerate(board.split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
                continue
            sq = (7 - r) * 8 + f
            t, is_w = PT_IDX[c.upper()], c.isupper()
            white += ft[(0 if is_w else 384) + t * 64 + sq]
            black += ft[(384 if is_w else 0) + t * 64 + (sq ^ 56)]
            f += 1
    us, them = (white, black) if stm == "w" else (black, white)
    s = int(np.clip(us, 0, 255) @ out[:H] + np.clip(them, 0, 255) @ out[H:]) + ob
    return int(s * scale / (255 * 64))

def main():
    nodes_path = pathlib.Path(sys.argv[1])
    out_json = pathlib.Path(sys.argv[2])
    arms = [a.split(":") for a in sys.argv[3:]]  # name:quant_bin:scale
    nodes = json.loads(nodes_path.read_text())
    res = {}
    for arm, qpath, scale_s in arms:
        scale = int(scale_s)
        q = np.fromfile(qpath, dtype="<i2", count=N).astype(np.int64)
        res[arm] = {"scale": scale, "scores": {}}
        for nd in nodes:
            res[arm]["scores"][nd["name"]] = eval_quant_fen(q, nd["fen"], scale)
    out_json.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()
