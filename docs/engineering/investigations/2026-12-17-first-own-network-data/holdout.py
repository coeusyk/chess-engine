"""Independent float and integer inference on bulletformat records. Usage: holdout.py FILE.bf LIMIT CHECKPOINT_DIR...   (torch, GPU if present)

Reads raw.bin (float) and quantised.bin (int16) and prints, per checkpoint: loss against sigmoid(score / 400) with no game result, the same with
the integer network, and the float against integer difference in centipawns. Nothing here comes from the trainer except the file layout.
"""
import pathlib
import sys

import numpy as np
import torch

H, N = 256, 768 * 256 + 256 + 512 + 1
dev = "cuda" if torch.cuda.is_available() else "cpu"


def records(path, limit, skip=0):
    r = np.fromfile(path, dtype=np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("score", "<i2"), ("result", "u1"), ("rest", "u1", 5)]), count=limit, offset=32 * skip)
    bits = np.unpackbits(r["occ"].copy().view("u1").reshape(-1, 8), axis=1, bitorder="little").astype(bool)
    row, sq = np.nonzero(bits)  # squares ascending inside a row, the order of the piece nibbles
    nib = np.empty((len(r), 32), "u1")
    nib[:, 0::2], nib[:, 1::2] = r["pcs"] & 15, r["pcs"] >> 4
    k = np.arange(len(row)) - np.concatenate([[0], np.cumsum(bits.sum(1))[:-1]])[row]
    pc = nib[row, k].astype(np.int64)
    theirs, t = pc >> 3, pc & 7
    us = np.full((len(r), 32), 768); them = us.copy()
    us[row, k] = theirs * 384 + t * 64 + sq
    them[row, k] = (1 - theirs) * 384 + t * 64 + (sq ^ 56)
    return torch.tensor(us), torch.tensor(them), r["score"].astype(np.float64)


def outputs(v, us, them, qa, unit):
    """Network output in units of `unit`; qa is the clip. Works for the float (1.0) and the integer (255) network."""
    v = torch.tensor(v, dtype=torch.float64, device=dev)
    ft = torch.cat([v[: 768 * H].reshape(768, H), torch.zeros(1, H, dtype=v.dtype, device=dev)])
    b, o, ob = v[768 * H: 769 * H], v[769 * H: 771 * H], v[771 * H]
    out = []
    for i in range(0, len(us), 16384):
        a, c = (ft[x[i:i + 16384].to(dev)].sum(1) + b for x in (us, them))
        out.append(((a.clamp(0, qa) @ o[:H] + c.clamp(0, qa) @ o[H:]) + ob) / unit)
    return torch.cat(out).cpu().numpy()


def main():
    us, them, score = records(sys.argv[1], int(sys.argv[2]))
    sig = lambda x: 1 / (1 + np.exp(-x))
    t = sig(score / 400)
    print(f"rows {len(t)}  constant {((t - t.mean()) ** 2).mean():.6f}")
    for d in sys.argv[3:]:
        f = outputs(np.fromfile(pathlib.Path(d) / "raw.bin", "<f4", N).astype(np.float64), us, them, 1.0, 1.0)
        q = outputs(np.fromfile(pathlib.Path(d) / "quantised.bin", "<i2", N).astype(np.float64), us, them, 255, 255 * 64)
        e = 400 * (f - q)
        print(f"{pathlib.Path(d).name}  loss {((sig(f) - t) ** 2).mean():.6f}  integer {((sig(q) - t) ** 2).mean():.6f}  float-integer cp mean abs {np.abs(e).mean():.2f} max {np.abs(e).max():.1f}  corr {np.corrcoef(f, np.clip(score, -1500, 1500))[0, 1]:.3f}", flush=True)


if __name__ == "__main__":
    main()
