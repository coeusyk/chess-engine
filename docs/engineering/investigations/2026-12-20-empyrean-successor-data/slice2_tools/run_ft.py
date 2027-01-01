"""Run one Slice 2 fine-tune arm with integrity checks.
Usage: run_ft.py TRAIN_FT_BIN CKPT_DIR TRAIN_BF HOLDOUT_BF OUT_DIR NAME SUPERBATCHES BATCHES LR HOURS
Writes OUT_DIR/accepted.json. Leaves original run.py untouched.
"""
import array
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import time

prog, ckpt, train_bf, hold_bf, out, name = (
    sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]), pathlib.Path(sys.argv[4]), pathlib.Path(sys.argv[5]), sys.argv[6]
)
supers, batches, lr, hours = int(sys.argv[7]), int(sys.argv[8]), float(sys.argv[9]), float(sys.argv[10])
N = [(768 * 256, 255), (256, 255), (512, 64), (1, 255 * 64)]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 24):
            h.update(b)
    return h.hexdigest()


def losses(text):
    rows = [l.split(",") for l in text.split("\n")[:-1] if l.count(",") == 2]
    by = {}
    for s, b, v in rows:
        by.setdefault(int(s), []).append((int(b), float(v)))
    return by


def stop_reason(by):
    if any(not math.isfinite(v) for r in by.values() for _, v in r):
        return "loss is not finite"
    means = [sum(v for _, v in r) / len(r) for s, r in sorted(by.items()) if r[-1][0] == batches - 1]
    return "loss diverged" if means and means[-1] > 2 * min(means) else None


def main():
    assert train_bf.stat().st_size % 32 == 0
    before = sha(train_bf)
    out.mkdir(parents=True)
    start = time.time()
    with open(out / "console.log", "wb") as log:
        p = subprocess.Popen(
            [prog, ckpt, str(train_bf), str(hold_bf), str(out), name, str(supers), str(batches), str(lr)],
            stdout=log, stderr=log,
        )
        why = None
        while p.poll() is None and not why:
            time.sleep(2)
            logs = sorted(out.glob(f"{name}-*/log.txt"), key=lambda f: f.stat().st_mtime)
            why = "time limit" if time.time() - start > hours * 3600 else stop_reason(losses(logs[-1].read_text())) if logs else None
        if why:
            p.kill()
        p.wait()
    seconds = time.time() - start
    last = out / f"{name}-{supers}"
    assert not why and p.returncode == 0, why or f"exit code {p.returncode}"
    by = losses((last / "log.txt").read_text())
    assert sorted(by) == list(range(1, supers + 1)) and all(r[-1][0] == batches - 1 for r in by.values()), "batches missing from the log"
    assert not stop_reason(by), stop_reason(by)
    raw = array.array("f", (last / "raw.bin").read_bytes()[: 4 * 197377])
    q = array.array("h", (last / "quantised.bin").read_bytes()[: 2 * 197377])
    assert len(raw) == len(q) == 197377 and all(map(math.isfinite, raw))
    at = 0
    for n, scale in N:
        for x, y in zip(raw[at: at + n], q[at: at + n]):
            assert abs(x * scale - y) <= 0.5001, "export does not match the weights"
        at += n
    assert sha(train_bf) == before, "training data changed"
    rec = {
        "name": name,
        "ckpt": ckpt,
        "lr": lr,
        "supers": supers,
        "batches": batches,
        "seconds": round(seconds),
        "total_batches": supers * batches,
        "total_presentations": supers * batches * 16384,
        "train_sha256": before,
        "raw_sha256": sha(last / "raw.bin"),
        "quantised_sha256": sha(last / "quantised.bin"),
        "mean_loss_by_superbatch": [round(sum(v for _, v in by[s]) / len(by[s]), 6) for s in sorted(by)],
    }
    (out / "accepted.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
