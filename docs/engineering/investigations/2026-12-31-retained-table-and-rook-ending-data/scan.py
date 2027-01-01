"""Full pass over the h512_s8_a training file: material counts, decoder check, class samples. Read-only on the input.

Record layout (bulletformat 1.8.0 ChessBoard, 32 bytes): occ u64, pcs 16 bytes (one nibble per occupied square in
ascending square order, low nibble first; bit 3 = not the side to move, bits 0-2 = P N B R Q K), score i16 (side to
move), result u8, ksq u8, opp_ksq u8 (mirrored), extra 3 bytes. The board is flipped so the side to move plays up.
"""
import hashlib
import json
import time
from collections import Counter
from pathlib import Path

import chess
import numpy as np

HERE = Path(__file__).resolve().parent
BF = HERE.parents[2] / "successor/slice2/base/train.bf"
DT = np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("score", "<i2"), ("result", "u1"), ("ksq", "u1"), ("opp_ksq", "u1"), ("extra", "u1", 3)])
CHUNK = 1 << 20
CLASSES = ["KRBvKR", "KRNvKR", "KRPvKR", "KQvKR", "KQvKP", "KBBvK", "KBNvK"]
SAMPLE = 20_000
SEED = 20261230
ORDER = "PNBRQK"


def side_key(pieces):
    return sum(1 << (4 * ORDER.index(c)) for c in pieces)


def side_name(key):
    return "".join(c * ((key >> (4 * ORDER.index(c))) & 15) for c in "KQRBNP")


def decode(r):
    board = chess.Board(None)
    occ, i = int(r["occ"]), 0
    while occ:
        sq = (occ & -occ).bit_length() - 1
        nib = (int(r["pcs"][i // 2]) >> (4 * (i & 1))) & 15
        board.set_piece_at(sq, chess.Piece((nib & 7) + 1, nib < 8))
        occ &= occ - 1
        i += 1
    board.turn = chess.WHITE
    return board


def encode(board, score):
    out = np.zeros((), dtype=DT)
    out["occ"] = board.occupied
    for i, sq in enumerate(chess.SquareSet(board.occupied)):
        p = board.piece_at(sq)
        out["pcs"][i // 2] |= (p.piece_type - 1 + (0 if p.color else 8)) << (4 * (i & 1))
    out["score"], out["result"] = score, 1
    out["ksq"], out["opp_ksq"] = board.king(chess.WHITE), board.king(chess.BLACK) ^ 56
    return out.tobytes()


def check(records):
    bad = Counter()
    for r in records:
        board = decode(r)
        fen = board.fen()
        if board.status() != chess.STATUS_VALID:
            bad["illegal"] += 1
            continue
        if board.is_check():
            bad["side to move in check"] += 1
        if encode(chess.Board(fen), int(r["score"])) != r.tobytes():
            bad["re-encoding differs"] += 1
    return dict(bad)


def main():
    start = time.process_time()
    total = BF.stat().st_size // 32
    step = total // 500
    sha = hashlib.sha256()
    men = np.zeros(33, np.int64)
    classes = Counter()
    keep = {c: [] for c in CLASSES}
    wanted = {}
    for c in CLASSES:
        a, b = (side_key(s) for s in c.split("v"))
        wanted[c] = (max(a, b) << 32) | min(a, b)
    ge3200 = over = offres = 0
    absmax = 0
    spread = []
    offset = 0
    with BF.open("rb") as f:
        while buf := f.read(CHUNK * 32):
            sha.update(buf)
            a = np.frombuffer(buf, DT)
            n = np.bitwise_count(a["occ"]).astype(np.uint8)
            men += np.bincount(n, minlength=33)
            s = np.abs(a["score"].astype(np.int32))
            ge3200 += int((s >= 3200).sum())
            over += int((s > 10_000).sum())
            absmax = max(absmax, int(s.max()))
            offres += int((a["result"] != 1).sum())
            spread.append(a[(-offset) % step::step].copy())
            offset += len(a)
            small = a[n <= 6]
            ns = n[n <= 6]
            nib = np.empty((len(small), 6), np.uint64)
            pcs = small["pcs"][:, :3]
            nib[:, 0::2] = pcs & 15
            nib[:, 1::2] = pcs >> 4
            bits = np.uint64(1) << (nib * np.uint64(4))
            bits[np.arange(6) >= ns[:, None]] = 0
            key = bits.sum(axis=1, dtype=np.uint64)
            mover, opp = key & np.uint64(0xFFFFFF), key >> np.uint64(32)
            ck = (np.maximum(mover, opp) << np.uint64(32)) | np.minimum(mover, opp)
            u, cnt = np.unique(ck, return_counts=True)
            classes.update(dict(zip(u.tolist(), cnt.tolist())))
            for c, k in wanted.items():
                sel = small[ck == np.uint64(k)]
                if len(sel):
                    keep[c].append(sel.copy())

    rng = np.random.default_rng(SEED)
    samples = {}
    for c in CLASSES:
        arr = np.concatenate(keep[c]) if keep[c] else np.empty(0, DT)
        assert len(arr) == classes[wanted[c]]
        samples[c] = arr[np.sort(rng.choice(len(arr), min(SAMPLE, len(arr)), replace=False))]
        keep[c] = None
    np.savez(HERE / "samples.npz", **samples)

    spread = np.concatenate(spread)
    checked = np.concatenate([spread] + [samples[c][:100] for c in CLASSES])
    with (HERE / "decoded-sample.txt").open("w") as out:
        for r in checked:
            out.write(f"{decode(r).fen()}\t{int(r['score'])}\n")

    def name(k):
        return f"{side_name(k >> 32)}v{side_name(k & 0xFFFFFFFF)}"

    result = {
        "file": "successor/slice2/base/train.bf",
        "sha256": sha.hexdigest(),
        "records": int(total),
        "men": {i: int(men[i]) for i in range(2, 33)},
        "buckets": {b: int(sum(men[i] for i in range(2, 33) if (i - 2) // 4 == b)) for b in range(8)},
        "le5": int(men[:6].sum()),
        "eq6": int(men[6]),
        "le7": int(men[:8].sum()),
        "abs_ge_3200": ge3200,
        "abs_gt_10000": over,
        "abs_max": absmax,
        "result_not_draw": offres,
        "classes": {c: int(classes[wanted[c]]) for c in CLASSES},
        "all_classes_le6": {name(k): v for k, v in sorted(classes.items(), key=lambda kv: -kv[1])},
        "decoder_check": {"records": int(len(checked)), "spread_over_file": int(len(spread)), "failures": check(checked)},
        "cpu_seconds": round(time.process_time() - start, 1),
    }
    (HERE / "scan.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "all_classes_le6"}))


if __name__ == "__main__":
    main()
