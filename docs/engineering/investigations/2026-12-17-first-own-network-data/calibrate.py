"""Fit the engine's integer output scale once on the holdout. Usage: calibrate.py HOLDOUT.bf HOLDOUT.tsv CLASSICAL_SCORES QUANTISED.bin

HOLDOUT.tsv is the first rows of HOLDOUT.bf as FEN, mover-relative score, from `prep dump`. K is fitted to Classical and held fixed. The scale is
the integer with the lowest error for the network at that K, with the engine's rounding and clipping applied after scaling, so a centipawn means
the same for both evaluators. Every row needs exactly one Classical score.
"""
import sys

import numpy as np

import holdout as h

lab = np.array([float(l.split("\t")[1]) for l in open(sys.argv[2])])
t = 1 / (1 + 10 ** (-np.clip(lab, -3200, 3200) / 400))
err = lambda a, k: np.mean((1 / (1 + 10 ** (-k * np.clip(a, -3200, 3200) / 400)) - t) ** 2)
classical = np.full(len(lab), np.nan)
for line in open(sys.argv[3]):
    i, v = line.split("\t")
    assert 0 <= int(i) < len(lab) and np.isnan(classical[int(i)]), f"row {i} twice or out of range"
    classical[int(i)] = int(v)
assert not np.isnan(classical).any(), "rows without a score"
us, them, score = h.records(sys.argv[1], len(lab))
assert (score == lab).all(), "the two holdout files do not match"
raw = h.outputs(np.fromfile(sys.argv[4], "<i2", h.N).astype(np.float64), us, them, 255, 1.0)
k = min(np.arange(0.2, 3.0, 0.001), key=lambda k: err(classical, k))
scale = min(range(50, 2001), key=lambda s: err(np.trunc(raw * s / (255 * 64)), k))
print(f"positions {len(lab)}  classical K {k:.3f} error {1e6 * err(classical, k):.0f}  network error {1e6 * err(np.trunc(raw * scale / (255 * 64)), k):.0f}  output scale {scale}")
assert 50 < scale < 2000
