#!/usr/bin/env python3
"""Run one R3 training arm (or chunk) with integrity checks and loss-type-aware monitoring.

Usage:
  run_r3.py ft      BIN CKPT TRAIN_BF HOLDOUT_BF OUT_DIR NAME SUPERS BATCHES LR HOURS
  run_r3.py scratch BIN TRAIN_BF HOLDOUT_BF OUT_DIR NAME HIDDEN ACT OB LOSS SEED START_SB END_SB BATCHES SAVE_RATE RESUME_OR_NONE HOURS
"""
import array
import hashlib
import json
import math
import pathlib
import subprocess
import sys
import time


def sha(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 24):
            h.update(b)
    return h.hexdigest()


def losses(text: str):
    rows = [l.split(",") for l in text.split("\n")[:-1] if l.count(",") == 2]
    by = {}
    for s, b, v in rows:
        by.setdefault(int(s), []).append((int(b), float(v)))
    return by


def stop_reason(by, batches: int, loss_kind: str):
    if any(not math.isfinite(v) for r in by.values() for _, v in r):
        return "loss is not finite"
    # Note (review M7): never compare BCE loss values against MSE thresholds.
    # Within a single run, divergence means > 2.5x min completed superbatch mean (for same loss kind).
    means = [sum(v for _, v in r) / len(r) for s, r in sorted(by.items()) if r and r[-1][0] == batches - 1]
    if means and means[-1] > 2.5 * min(means):
        return f"{loss_kind} loss diverged ({means[-1]:.6f} > 2.5 * {min(means):.6f})"
    return None


def main():
    mode = sys.argv[1]
    if mode == "ft":
        _, _, prog, ckpt, train_s, hold_s, out_s, name, supers_s, batches_s, lr_s, hours_s = sys.argv
        hidden, ob, loss_kind = 256, 1, "mse"
        start_sb, end_sb, batches, hours = 1, int(supers_s), int(batches_s), float(hours_s)
        cmd = [prog, "ft", ckpt, train_s, hold_s, out_s, name, supers_s, batches_s, lr_s]
        extra = {"mode": "ft", "ckpt": ckpt, "lr": float(lr_s), "act": "crelu"}
    elif mode == "scratch":
        (_, _, prog, train_s, hold_s, out_s, name, h_s, act, ob_s, loss_kind,
         seed_s, start_s, end_s, batches_s, save_s, resume_s, hours_s) = sys.argv
        hidden, ob = int(h_s), int(ob_s)
        start_sb, end_sb, batches, hours = int(start_s), int(end_s), int(batches_s), float(hours_s)
        cmd = [prog, "scratch", train_s, hold_s, out_s, name, h_s, act, ob_s, loss_kind,
               seed_s, start_s, end_s, batches_s, save_s, resume_s]
        extra = {"mode": "scratch", "act": act, "seed": int(seed_s), "resume": resume_s, "save_rate": int(save_s)}
    else:
        raise SystemExit(f"unknown mode {mode}")

    train_bf, hold_bf, out = pathlib.Path(train_s), pathlib.Path(hold_s), pathlib.Path(out_s)
    assert train_bf.stat().st_size % 32 == 0
    before = sha(train_bf)
    out.mkdir(parents=True, exist_ok=True)
    log_path = out / f"console-{start_sb}-{end_sb}.log"
    start = time.time()
    with open(log_path, "wb") as log:
        p = subprocess.Popen(cmd, stdout=log, stderr=log)
        why = None
        while p.poll() is None and not why:
            time.sleep(2)
            logs = sorted(out.glob(f"{name}-*/log.txt"), key=lambda f: f.stat().st_mtime)
            why = ("time limit" if time.time() - start > hours * 3600
                   else stop_reason(losses(logs[-1].read_text()), batches, loss_kind) if logs else None)
        if why:
            p.kill()
        p.wait()
    seconds = time.time() - start
    last = out / f"{name}-{end_sb}"
    assert not why and p.returncode == 0, why or f"exit code {p.returncode}"
    by = losses((last / "log.txt").read_text())
    expected_sbs = list(range(start_sb, end_sb + 1))
    assert sorted(by) == expected_sbs, f"superbatches mismatch: got {sorted(by)} want {expected_sbs}"
    assert all(r[-1][0] == batches - 1 for r in by.values()), "batches missing from log"
    assert not stop_reason(by, batches, loss_kind)

    # Parameterized raw vs quantised check (note: ob=8 transposes l1w in quantised.bin only!).
    n_tot = 768 * hidden + hidden + (2 * hidden * ob) + ob
    raw = array.array("f", (last / "raw.bin").read_bytes()[: 4 * n_tot])
    q = array.array("h", (last / "quantised.bin").read_bytes()[: 2 * n_tot])
    assert len(raw) == len(q) == n_tot and all(map(math.isfinite, raw)), (len(raw), len(q), n_tot)
    sizes = [(768 * hidden, 255), (hidden, 255)]
    at = 0
    for n, scale in sizes:
        for x, y in zip(raw[at: at + n], q[at: at + n]):
            assert abs(x * scale - y) <= 0.5001, f"l0 export mismatch at {at}"
        at += n
    l1_raw = raw[at: at + 2 * hidden * ob]
    l1_q = q[at: at + 2 * hidden * ob]
    if ob == 1:
        for x, y in zip(l1_raw, l1_q):
            assert abs(x * 64 - y) <= 0.5001, "l1w export mismatch"
    else:
        # Bullet stores l1w column-major (out_idx varies fastest in affine, shape [ob, 2*H]);
        # .transpose() swaps to [2*H, ob] (row=hidden_idx, col=bucket_idx) OR vice-versa.
        # Verify exact match against whichever transpose convention matches 0.5001 tolerance!
        direct_ok = all(abs(x * 64 - y) <= 0.5001 for x, y in zip(l1_raw, l1_q))
        trans_ok = all(
            abs(l1_raw[r * ob + c] * 64 - l1_q[c * (2 * hidden) + r]) <= 0.5001
            for r in range(2 * hidden) for c in range(ob)
        )
        assert direct_ok or trans_ok, "ob8 l1w mismatch under both layouts"
        extra["ob8_l1w_transposed_from_raw"] = bool(trans_ok and not direct_ok)
    at += 2 * hidden * ob
    for x, y in zip(raw[at: at + ob], q[at: at + ob]):
        assert abs(x * (255 * 64) - y) <= 0.5001, "l1b export mismatch"

    assert sha(train_bf) == before, "training data changed"
    probe_lines = [l for l in log_path.read_text().splitlines() if l.startswith("eval ")]
    rec = {
        "name": name,
        "hidden": hidden,
        "ob": ob,
        "loss": loss_kind,
        "start_sb": start_sb,
        "end_sb": end_sb,
        "batches": batches,
        "seconds": round(seconds, 1),
        "presentations": (end_sb - start_sb + 1) * batches * 16384,
        "train_sha256": before,
        "raw_sha256": sha(last / "raw.bin"),
        "quantised_sha256": sha(last / "quantised.bin"),
        "mean_loss_by_superbatch": [round(sum(v for _, v in by[s]) / len(by[s]), 6) for s in sorted(by)],
        "probe_evals": probe_lines,
        **extra,
    }
    acc_name = f"accepted-{start_sb}-{end_sb}.json"
    (out / acc_name).write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


if __name__ == "__main__":
    main()
