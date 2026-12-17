"""Check the final training files against the raw export with code that shares nothing with prep.rs: boards are compared as text.
Usage: independent_check.py PREP_PROGRAM DATA_DIR YARDSTICK_FENS SHARD.parquet RAW_ROWS TRAIN_ROWS   (needs pyarrow 21.0.0)

1. The 1,000,000 holdout positions, the first TRAIN_ROWS training positions and the yardstick share no position, colour flip or file mirror.
2. For every position of the first RAW_ROWS raw rows found in those training rows: the stored score is the deepest evaluation's first variation,
   positive for the side to move. Differences are possible only where a colour-flipped twin or other castling rights had a deeper evaluation.
"""
import subprocess
import sys

import pyarrow.parquet as pq

prep, data, yard, shard, raw_rows, train_rows = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])


def mover(fen):
    board, stm = fen.split()[:2]
    return board if stm == "w" else "/".join(reversed(board.split("/"))).swapcase()


canon = lambda b: min(b, "/".join(r[::-1] for r in b.split("/")))


def dump(name, n):
    p = subprocess.Popen([prep, "dump", f"{data}/{name}", str(n)], stdout=subprocess.PIPE, text=True)
    for line in p.stdout:
        fen, score, _ = line.split("\t")
        yield fen.split()[0], int(score)


hold = {canon(b) for b, _ in dump("holdout.bf", 10**6)}
yards = {canon(mover(l)) for l in open(yard)}
train = dict(dump("train.bf", train_rows))
shared = sum(canon(b) in hold for b in train), sum(canon(b) in yards for b in train), len(hold & yards)
print(f"holdout {len(hold)}  yardstick {len(yards)}  training sample {len(train)}  shared (training/holdout, training/yardstick, holdout/yardstick) {shared}")
assert shared == (0, 0, 0) and len(train) == train_rows

same = other = flipped = black = 0
cur, best = None, None


def close():
    global same, other, flipped, black
    b = mover(cur)
    if b not in train or best[1] is None:
        return
    want = best[1] if cur.split()[1] == "w" else -best[1]
    black += cur.split()[1] == "b"
    same += train[b] == want
    other += train[b] != want
    flipped += train[b] == -want != want and abs(want) > 50


n = 0
for batch in pq.ParquetFile(shard).iter_batches(200000, columns=["fen", "depth", "knodes", "cp"]):
    for fen, d, k, cp in zip(*(c.to_pylist() for c in batch.columns)):
        if fen != cur:
            if cur:
                close()
            cur, best = fen, ((-1, -1), None)
        if (d, k) > best[0]:
            best = ((d, k), cp)
    n += batch.num_rows
    if n >= raw_rows:
        break
print(f"raw rows {n}  positions found in the training sample {same + other} (black to move {black})  same label {same}  other label {other}  opposite sign {flipped}")
assert same > 0.98 * (same + other) and flipped <= 0.001 * (same + other)
