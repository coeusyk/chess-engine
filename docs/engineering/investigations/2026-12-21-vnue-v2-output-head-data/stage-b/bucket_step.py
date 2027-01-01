#!/usr/bin/env python3
"""Step at a bucket boundary, for information (plan Task 6, protocol section 8).

On 2,000 holdout positions with 30, 26, 22, 18, 14, 10 or 6 pieces (the first position of each bucket 7..1,
just above its lower edge), the difference in cp between the score of the position's own bucket and the score
of the bucket below it, same position, same accumulators. First positions in file order: 286 for each of the
first five piece counts and 285 for the last two. Median and 95th percentile (linear interpolation) of the
absolute difference, overall and per boundary. Exact integers from quantised.bin, no engine.

Usage: bucket_step.py QUANTISED.bin HIDDEN ACTIVATION SCALE HOLDOUT.bf
"""
import json
import sys

import numpy as np

from parity_v2 import QA, head, read_quantised

PIECE_COUNTS = (30, 26, 22, 18, 14, 10, 6)
TAKE = (286, 286, 286, 286, 286, 285, 285)
REC = np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("score", "<i2"), ("result", "u1"), ("rest", "u1", 5)])


def accumulators(rec, ft, bias):
    """Mover's and opponent's accumulator. The record is mover-relative: nibble bit 3 marks the opponent's pieces."""
    us, them = bias.copy(), bias.copy()
    squares = [s for s in range(64) if (int(rec["occ"]) >> s) & 1]
    for k, sq in enumerate(squares):
        byte = int(rec["pcs"][k // 2])
        nib = byte >> 4 if k % 2 else byte & 15
        theirs, t = nib >> 3, nib & 7
        us += ft[theirs * 384 + t * 64 + sq]
        them += ft[(1 - theirs) * 384 + t * 64 + (sq ^ 56)]
    return us, them, len(squares)


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    qbin, H, activation, scale, holdout = sys.argv[1:]
    H, scale = int(H), int(scale)
    net = read_quantised(qbin, H, 8)
    recs = np.fromfile(holdout, dtype=REC)
    counts = np.array([bin(int(o)).count("1") for o in recs["occ"]])
    diffs, per = [], {}
    for n, take in zip(PIECE_COUNTS, TAKE):
        idx = np.nonzero(counts == n)[0][:take]
        if len(idx) < take:
            sys.exit(f"holdout has only {len(idx)} positions with {n} pieces, need {take}")
        b = (n - 2) // 4
        d = []
        for i in idx:
            us, them, pieces = accumulators(recs[i], net[0], net[1])
            assert pieces == n
            own, _ = head(us, them, net, activation, b, scale)
            below, _ = head(us, them, net, activation, b - 1, scale)
            d.append(abs(own - below))
        per[f"{n}_pieces_bucket_{b}_vs_{b - 1}"] = {"positions": len(d), "median_abs_cp": float(np.median(d)),
                                                    "p95_abs_cp": round(float(np.percentile(d, 95)), 2), "max_abs_cp": int(max(d))}
        diffs += d
    res = {"quantised": "/".join(qbin.rsplit("/", 3)[-3:-1]), "activation": activation, "scale": scale, "positions": len(diffs),
           "percentile_method": "linear", "overall": {"median_abs_cp": float(np.median(diffs)),
                                                      "p95_abs_cp": round(float(np.percentile(diffs, 95)), 2),
                                                      "max_abs_cp": int(max(diffs))},
           "per_boundary": per}
    print(json.dumps(res, indent=1))
    print(f"bucket_step {res['quantised']}: {len(diffs)} positions, median {res['overall']['median_abs_cp']} cp, "
          f"p95 {res['overall']['p95_abs_cp']} cp")


if __name__ == "__main__":
    main()
