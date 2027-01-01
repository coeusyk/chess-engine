#!/usr/bin/env python3
"""Exact integer parity check comparing Python int64 reference on quantised.bin vs Vex UCI `eval`
for ANY hidden width H (256, 512, 1024). Note: skips positions where classicalOwns triggers?
No: uses `eval` which prints `networkScore`? Wait: check both exact match and report any classicalOwns rows!
Actually uses `debug` / checks exact FENs with >= 8 pieces (so classicalOwns is guaranteed false!).
Usage: parity_r3.py JAR NETWORK.nnue QUANTISED.bin H SCALE FENS_FILE LIMIT
"""
import re
import subprocess
import sys

import numpy as np


def py_eval(ft, bias, out, ob, H, scale, fen):
    board, stm = fen.split()[:2]
    white, black = bias.copy(), bias.copy()
    for r, row in enumerate(board.split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
                continue
            sq = (7 - r) * 8 + f
            t, is_w = "pnbrqk".index(c.lower()), c.isupper()
            white += ft[(0 if is_w else 384) + t * 64 + sq]
            black += ft[(384 if is_w else 0) + t * 64 + (sq ^ 56)]
            f += 1
    us, them = (white, black) if stm == "w" else (black, white)
    s = int(np.clip(us, 0, 255) @ out[:H] + np.clip(them, 0, 255) @ out[H:]) + ob
    # Java integer truncation toward zero
    return int(np.trunc(s * scale / (255 * 64)))


def main():
    jar, nnue, qbin, H, scale, fens_file, limit = (
        sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6], int(sys.argv[7])
    )
    n = 768 * H + 3 * H + 1
    v = np.frombuffer(open(qbin, "rb").read(), dtype="<i2", count=n).astype(np.int64)
    ft, bias, out, ob = v[: 768 * H].reshape(768, H), v[768 * H: 769 * H], v[769 * H: 771 * H], int(v[-1])
    fens = []
    for line in open(fens_file):
        fen = line.strip()
        if not fen:
            continue
        # Only >= 8 pieces so classicalOwns never interferes
        if sum(1 for c in fen.split()[0] if c.isalpha()) >= 8:
            fens.append(fen)
        if len(fens) >= limit:
            break
    inp = (f"uci\nsetoption name EvalType value NNUE\nsetoption name EvalFile value {nnue}\n"
           f"setoption name StrictNnue value true\nisready\n")
    for fen in fens:
        inp += f"position fen {fen}\neval\n"
    inp += "quit\n"
    res = subprocess.run(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar],
                         input=inp, capture_output=True, text=True, check=True)
    # Parse `int16 score  +123 cp` lines from NnueEvaluator.explainEval
    vex_scores = []
    for line in res.stdout.splitlines():
        m = re.search(r"int16 score\s+([+-]?\d+)\s+cp", line)
        if m:
            vex_scores.append(int(m.group(1)))
    assert len(vex_scores) == len(fens), f"parsed {len(vex_scores)} != {len(fens)}"
    diffs = [abs(py_eval(ft, bias, out, ob, H, scale, f) - s) for f, s in zip(fens, vex_scores)]
    exact = sum(d == 0 for d in diffs)
    print(f"parity_r3 H={H} scale={scale}: positions={len(diffs)} exact={exact} max_abs_diff={max(diffs)}")
    assert exact == len(diffs) and max(diffs) == 0, f"PARITY FAIL: max_diff={max(diffs)}"


if __name__ == "__main__":
    main()
