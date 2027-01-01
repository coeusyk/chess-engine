#!/usr/bin/env python3
"""Converts bullet's quantised.bin (H256-class network, QA 255, QB 64) to a VNUE version 2 file.

Usage: convert_vnue_v2.py QUANTISED.bin OUT.nnue NAME HIDDEN ACTIVATION BUCKETS SCALE
  ACTIVATION crelu | screlu, BUCKETS 1 | 8.

quantised.bin layout (little-endian i16): feature weights 768 x H, H biases, output weights bucket by
bucket (BUCKETS x 2H, the mover's half first), one i16 bias per bucket, then bullet's filler
("bullet" repeated) up to a multiple of 64 bytes. The output is reproducible byte for byte:
trainerCommit and createdAtEpochSeconds are fixed. Exit status 2 means the input was refused.
"""
import hashlib
import json
import struct
import sys

import numpy as np

QA, QB = 255, 64
INT32_MAX = 2**31 - 1
TRAINER_COMMIT = "bullet-d8a6bee2"
ACTIVATIONS = {"crelu": 0, "screlu": 1}
FILLER = b"bullet"


class Refused(Exception):
    pass


def utf(s: str) -> bytes:
    # writeUTF agrees with ASCII for U+0001..U+007F only, so nothing else is accepted.
    if not s or any(not 1 <= ord(c) <= 0x7F for c in s):
        raise Refused("name must be non-empty ASCII U+0001 to U+007F")
    return struct.pack(">H", len(s)) + s.encode("ascii")


def convert(raw: bytes, name: str, H: int, activation: str, buckets: int, scale: int):
    """Returns (file bytes, info dict). Raises Refused before producing anything."""
    if activation not in ACTIVATIONS:
        raise Refused(f"activation must be crelu or screlu, got {activation!r}")
    if buckets not in (1, 8):
        raise Refused(f"buckets must be 1 or 8, got {buckets}")
    if not 1 <= scale <= 10_000:
        raise Refused(f"scale {scale} outside 1..10000")
    if not 1 <= H <= 4096:
        raise Refused(f"hidden width {H} outside 1..4096")
    name_bytes = utf(name)

    n = 768 * H + H + buckets * 2 * H + buckets
    padded = (2 * n + 63) // 64 * 64
    if len(raw) != padded:
        raise Refused(f"size {len(raw)} != expected {padded} for H={H} buckets={buckets}")
    pad = raw[2 * n:]
    if pad != (FILLER * (len(pad) // len(FILLER) + 1))[: len(pad)]:
        raise Refused("padding is not bullet's filler, so it may hold data")

    v = np.frombuffer(raw, dtype="<i2", count=n).astype(np.int64)
    ft = v[: 768 * H].reshape(768, H)
    bias = v[768 * H: 769 * H]
    out = v[769 * H: 769 * H + buckets * 2 * H].reshape(buckets, 2 * H)
    out_bias = v[n - buckets: n]

    # Worst case per neuron: bias plus the 32 largest (or most negative) weights, as NnueNetwork checks.
    hi = bias + np.sort(np.maximum(ft, 0), axis=0)[-32:].sum(axis=0)
    lo = bias + np.sort(np.minimum(ft, 0), axis=0)[:32].sum(axis=0)
    max_hi, min_lo = int(hi.max()), int(lo.min())
    if max_hi > 32767 or min_lo < -32768:
        raise Refused(f"accumulator bounds [{min_lo}, {max_hi}] outside int16")

    factor = QA * QA if activation == "screlu" else QA
    halves = np.abs(out).reshape(buckets, 2, H).sum(axis=2)
    max_half = int(halves.max())
    if factor * max_half > INT32_MAX:
        raise Refused(f"output half sum {max_half} x {factor} exceeds {INT32_MAX}")

    idx = np.arange(768)
    ft_vex = ft[(idx & ~63) | ((idx & 63) ^ 56)]  # rank flip, bullet a1=0 to Vex a8=0
    be = lambda a: a.astype(">i2").tobytes()
    data = (b"VNUE"
            + struct.pack(">10i", 2, 1, 1, H, 1, QA, QB, scale, ACTIVATIONS[activation], buckets)
            + name_bytes + utf(TRAINER_COMMIT) + struct.pack(">q", 0)
            + be(ft_vex) + be(bias) + be(out) + out_bias.astype(">i4").tobytes())
    info = {"name": name, "formatVersion": 2, "hiddenWidth": H, "qa": QA, "qb": QB, "outputScale": scale,
            "activation": activation, "outputBuckets": buckets, "trainerCommit": TRAINER_COMMIT,
            "createdAtEpochSeconds": 0, "accumulatorBounds": [min_lo, max_hi],
            "largestHalfSum": max_half, "halfSumFactor": factor,
            "largestHalfShareOfInt": round(factor * max_half / INT32_MAX, 4),
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return data, info


def main():
    if len(sys.argv) != 8:
        sys.exit(__doc__)
    in_bin, out_nnue, name, H, activation, buckets, scale = sys.argv[1:]
    try:
        data, info = convert(open(in_bin, "rb").read(), name, int(H), activation, int(buckets), int(scale))
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        sys.exit(2)
    open(out_nnue, "wb").write(data)
    print(json.dumps(info))


if __name__ == "__main__":
    main()
