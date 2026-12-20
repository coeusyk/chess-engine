"""Re-encode bullet's quantised.bin in Vex's VNUE container. Usage: convert.py IN OUT NAME [SCALE, default 400]. Weights are unchanged.

bullet (Chess768, clipped ReLU) and Vex use: feature = relative colour * 384 + type * 64 + relative square, us then them, clipped ReLU, (dot + bias) * 400 / (255 * 64).
Two differences only: bullet numbers a1 = 0 and Vex a8 = 0, and bullet stores little endian and Vex big endian.
"""
import struct
import sys

import numpy as np

H = 256
raw = open(sys.argv[1], "rb").read()
n = 768 * H + H + 2 * H + 1
assert len(raw) == (2 * n + 63) // 64 * 64, len(raw)
v = np.frombuffer(raw, dtype="<i2", count=n)
ft = v[: 768 * H].reshape(768, H)
bias, out, out_bias = v[768 * H: 769 * H], v[769 * H: 771 * H], int(v[771 * H])
idx = np.arange(768)
ft = ft[(idx & ~63) | ((idx & 63) ^ 56)]


def utf(s: str) -> bytes:
    return struct.pack(">H", len(s)) + s.encode("ascii")


with open(sys.argv[2], "wb") as f:
    f.write(b"VNUE" + struct.pack(">8i", 1, 1, 1, H, 1, 255, 64, int((sys.argv[4:] or [400])[0])) + utf(sys.argv[3]) + utf("bullet-d8a6bee2") + struct.pack(">q", 0))
    for a in (ft, bias, out):
        f.write(a.astype(">i2").tobytes())
    f.write(struct.pack(">i", out_bias))
print("ft abs max", np.abs(ft).max(), "rms", round(float(np.sqrt((ft.astype(float) ** 2).mean())), 1), "out abs sum * qa", int(np.abs(out.astype(int)).sum()) * 255)
