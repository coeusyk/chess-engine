#!/usr/bin/env python3
"""Rewrites a VNUE version 1 file as version 2: CReLU, BUCKETS identical copies of the output weights and bias.

Same uuid, trainer commit, timestamp, scale and weights, so that the version 2 engine path can be timed on
the same search tree as the version 1 file. Version 1 scores equal the version 2 scores only where they lie
inside the version 2 score bound of +-30,000 cp.

Usage: v1_to_v2.py IN_V1.nnue OUT_V2.nnue BUCKETS   (BUCKETS 1 or 8)
"""
import hashlib
import struct
import sys


def convert(v1: bytes, buckets: int) -> bytes:
    try:
        return _convert(v1, buckets)
    except struct.error as e:
        raise ValueError(f"truncated header: {e}")


def _convert(v1: bytes, buckets: int) -> bytes:
    if buckets not in (1, 8):
        raise ValueError(f"buckets must be 1 or 8, got {buckets}")
    if v1[:4] != b"VNUE":
        raise ValueError("not a VNUE file")
    version, arch, fset, H, quant, qa, qb, scale = struct.unpack_from(">8i", v1, 4)
    if version != 1:
        raise ValueError(f"expected format version 1, got {version}")
    pos = 36
    strings = []
    for _ in range(2):  # uuid, trainer commit: copied as the raw length-prefixed bytes
        n, = struct.unpack_from(">H", v1, pos)
        strings.append(v1[pos: pos + 2 + n])
        pos += 2 + n
    stamp = v1[pos: pos + 8]
    pos += 8
    ft_end, bias_end, out_end = pos + 2 * 768 * H, pos + 2 * 769 * H, pos + 2 * 771 * H
    if len(v1) != out_end + 4:
        raise ValueError(f"size {len(v1)} != expected {out_end + 4} for H={H}")
    out, out_bias = v1[bias_end:out_end], v1[out_end:]
    head = struct.pack(">10i", 2, arch, fset, H, quant, qa, qb, scale, 0, buckets)
    return b"VNUE" + head + strings[0] + strings[1] + stamp + v1[pos:bias_end] + out * buckets + out_bias * buckets


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    try:
        data = convert(open(sys.argv[1], "rb").read(), int(sys.argv[3]))
    except ValueError as e:
        sys.exit(f"refused: {e}")
    open(sys.argv[2], "wb").write(data)
    print(f"wrote {sys.argv[2]}: {len(data)} bytes sha256 {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
