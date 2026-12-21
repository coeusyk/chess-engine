#!/usr/bin/env python3
"""Widen a VNUE v1 network with neurons that do nothing, to time a wider layer on an unchanged search tree.

The added feature weights, biases and output weights are zero, so every evaluation is the same integer and the engine
searches exactly the same nodes. The difference in time is the cost of the width alone. This is a measuring aid and not
a trained network.

usage: pad_network.py IN.nnue OUT.nnue WIDTH
"""
import struct
import sys

import numpy as np

FEATURES = 768


def main(src, dst, width):
    b = open(src, "rb").read()
    old = struct.unpack(">i", b[16:20])[0]
    if b[:4] != b"VNUE" or width < old:
        raise SystemExit("not a VNUE file, or the new width is smaller")
    pos = 36
    for _ in range(2):  # networkUuid, trainerCommit
        pos += 2 + struct.unpack(">H", b[pos:pos + 2])[0]
    pos += 8
    w = np.frombuffer(b, dtype=">i2", offset=pos, count=(FEATURES + 3) * old)
    if len(b) != pos + w.nbytes + 4:
        raise SystemExit("unexpected length")
    ft, bias, us, them = w[:FEATURES * old].reshape(FEATURES, old), *w[FEATURES * old:].reshape(3, old)
    name = b"padded-%d" % width
    commit_at = 38 + struct.unpack(">H", b[36:38])[0]
    head = b[:16] + struct.pack(">i", width) + b[20:36] + struct.pack(">H", len(name)) + name + b[commit_at:pos]
    grow = ((0, 0), (0, width - old))
    body = np.concatenate([np.pad(ft, grow).ravel(), *(np.pad(x, grow[1]) for x in (bias, us, them))]).astype(">i2")
    open(dst, "wb").write(head + body.tobytes() + b[-4:])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
