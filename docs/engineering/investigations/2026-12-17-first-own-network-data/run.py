"""Run the one training under its limits. Usage: run.py TRAIN_PROGRAM DATA_DIR OUT_DIR NAME SUPERBATCHES BATCHES HOURS   (standard library only)

Refuses an existing OUT_DIR. Kills the run at HOURS, on a non-finite loss, or when the mean loss of a superbatch is over twice the lowest one so
far. Accepts it only if the last batch of every superbatch was logged, the data file did not change, and the last checkpoint holds finite weights whose rounding gives
the exported file byte for byte. Writes OUT_DIR/accepted.json.
"""
import array
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import time

prog, data, out, name = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4]
supers, batches, hours = int(sys.argv[5]), int(sys.argv[6]), float(sys.argv[7])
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
    train = data / "train.bf"
    assert train.stat().st_size % 32 == 0
    before = sha(train)
    out.mkdir(parents=True)
    start = time.time()
    with open(out / "console.log", "wb") as log:
        p = subprocess.Popen([prog, train, data / "holdout.bf", out, name, str(supers), str(batches), "1"], stdout=log, stderr=log)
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
    raw, q = array.array("f", (last / "raw.bin").read_bytes()[: 4 * 197377]), array.array("h", (last / "quantised.bin").read_bytes()[: 2 * 197377])
    assert len(raw) == len(q) == 197377 and all(map(math.isfinite, raw))
    at = 0
    for n, scale in N:
        for x, y in zip(raw[at: at + n], q[at: at + n]):
            assert abs(x * scale - y) <= 0.5001, "export does not match the weights"
        at += n
    assert sha(train) == before, "training data changed"
    (out / "accepted.json").write_text(json.dumps({"seconds": round(seconds), "batches": supers * batches, "train_sha256": before, "raw_sha256": sha(last / "raw.bin"), "quantised_sha256": sha(last / "quantised.bin"), "mean_loss_by_superbatch": [round(sum(v for _, v in by[s]) / len(by[s]), 6) for s in sorted(by)]}, indent=1) + "\n")
    print((out / "accepted.json").read_text())


if sys.argv[1:] and __name__ == "__main__":
    main()
