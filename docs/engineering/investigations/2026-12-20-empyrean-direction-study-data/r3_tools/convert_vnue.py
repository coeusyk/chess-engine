#!/usr/bin/env python3
"""Parameterized VNUE v1 exporter supporting H=256, 512, 1024 (crelu, ob=1, QA=255, QB=64).
Verifies worst-case top-32 int16 accumulator bounds and dotFitsInt (qa * sum(|l1w|) <= INT32_MAX).

Usage: convert_vnue.py QUANTISED.bin OUT.nnue NAME HIDDEN SCALE
"""
import struct
import sys

import numpy as np

QA, QB = 255, 64


def utf(s: str) -> bytes:
    return struct.pack(">H", len(s)) + s.encode("ascii")


def main():
    in_bin, out_nnue, name = sys.argv[1], sys.argv[2], sys.argv[3]
    H, scale = int(sys.argv[4]), int(sys.argv[5])
    raw = open(in_bin, "rb").read()
    n = 768 * H + H + 2 * H + 1
    expected_bytes = (2 * n + 63) // 64 * 64
    assert len(raw) == expected_bytes, f"size {len(raw)} != expected {expected_bytes} for H={H}"
    v = np.frombuffer(raw, dtype="<i2", count=n)
    ft = v[: 768 * H].reshape(768, H)
    bias, out, out_bias = v[768 * H: 769 * H], v[769 * H: 771 * H], int(v[771 * H])

    # Validate NnueNetwork.validateAccumulatorBounds worst-case top-32 active features per neuron
    worst_hi = int(bias.astype(np.int64).max())
    worst_lo = int(bias.astype(np.int64).min())
    max_hi = max(int(bias[j]) + int(np.sort(np.maximum(0, ft[:, j].astype(np.int64)))[-32:].sum()) for j in range(H))
    min_lo = min(int(bias[j]) + int(np.sort(np.minimum(0, ft[:, j].astype(np.int64)))[:32].sum()) for j in range(H))
    assert max_hi <= 32767 and min_lo >= -32768, f"accumulator overflow risk: [{min_lo}, {max_hi}]"

    # Validate NnueEvaluator.dotFitsInt
    abs_sum_qa = int(np.abs(out.astype(np.int64)).sum()) * QA
    fits_int = abs_sum_qa <= (2**31 - 1)

    # Flip rank index (a1=0 in bullet -> a8=0 in Vex)
    idx = np.arange(768)
    ft_vex = ft[(idx & ~63) | ((idx & 63) ^ 56)]
    with open(out_nnue, "wb") as f:
        f.write(b"VNUE" + struct.pack(">8i", 1, 1, 1, H, 1, QA, QB, scale) + utf(name) + utf("bullet-d8a6bee2") + struct.pack(">q", 0))
        for a in (ft_vex, bias, out):
            f.write(a.astype(">i2").tobytes())
        f.write(struct.pack(">i", out_bias))
    print(f"wrote {out_nnue}: H={H} scale={scale} ft_max={int(np.abs(ft).max())} "
          f"acc_bounds=[{min_lo},{max_hi}] qa*sum|l1w|={abs_sum_qa:,} dotFitsInt={fits_int} "
          f"l1_range=[{int(out.min())},{int(out.max())}] ob={out_bias} bytes={len(open(out_nnue,'rb').read())}")


if __name__ == "__main__":
    main()
