"""Corrected-label NNUE data ladder (roadmap section 5.2), as three small subcommands.

    python -m scripts.ladder_corrected_labels measure   DATASET_DIR --rows N [--steps S] [--out FILE]
    python -m scripts.ladder_corrected_labels train-arm DATASET_DIR OUTPUT_DIR --size N --scale {k62,k400}
    python -m scripts.ladder_corrected_labels eval      DATASET_DIR CHECKPOINT --k K
    python -m scripts.ladder_corrected_labels train-mixed DATASET_DIR OUTPUT_DIR --scale {k62,k400}   (data ablation arm C)

DATASET_DIR is one Stage 1 directory acquired by `acquire_stage1_lichess.py` (mover-relative, which
`require_mover_relative_stage1` enforces). The first SKIP_ROWS rows are never used: the repaired 20k and 100k Stage 1
sets that every earlier net trained on come from the start of the same dump (the first 50k rows of a fresh acquisition
share 49,991 positions with the 100k set), so a holdout there would not be clean for the E-3 control. The next
HOLDOUT_ROWS rows are the common clean holdout, shared by every arm and every control. An arm of size N trains on the
next N rows, so 100k, 1M and 5M are nested prefixes of one acquisition and differ only in how much data they see. Exact
duplicates (`position_key`) of the holdout, and repeats inside the training rows, are skipped while taking rows, so each
arm has exactly N unique rows. A dataset therefore needs about SKIP_ROWS + HOLDOUT_ROWS + N rows plus a margin for
duplicates (about 0.06% of rows in the first 1.05M).

The recipe is the existing one (P1-G04's schedule shape): (768 to 256) x 2 to 1, QA 127, QB 64, Adam, batch 256, lr
0.01 with a 200-step warmup and cosine decay, seed 42, K as below, and a fixed number of passes over each arm's rows.
Fixed passes mean steps grow with N, so the ladder scales data and training compute together. It does not isolate
dataset size. Training defaults to the CPU: at batch 256 it is faster end to end than CUDA (about 40k against 34k
samples per second, because feature encoding and launch overhead dominate), and `--device cuda` stays available.

The common holdout also drops every position that an earlier net trained on (HISTORICAL_DATASETS) and repeats inside
the block, so it is clean for the repaired historical control as well as the arms.

Scales: `k62` is K = 2.773456 (a logistic scale of about 62.6 cp, the existing trainer value) and `k400` is
K = 1/ln(10) (a logistic scale of 400 cp). The model's `OUTPUT_SCALE` stays 400 in both.

Nothing runs on import, and train-arm refuses an existing output directory (the phase scripts have no such guard).
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import resource
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Tuple

import torch

from trainer.contracts import PositionRecord
from trainer.dataset.lichess_perspective import require_mover_relative_stage1
from trainer.dataset.stockfish_provider import StockfishLabeledProvider
from trainer.dataset.text_provider import TextDatasetProvider
from trainer.dataset.transform import position_key
from trainer.model.network import NnueNet
from trainer.model.train import TrainingConfig, resolve_device, train
from trainer.validation.validator import evaluate_held_out

HIDDEN_WIDTH, QA, QB, OUTPUT_SCALE = 256, 127, 64, 400
BATCH_SIZE, LEARNING_RATE, WARMUP_STEPS, SEED = 256, 0.01, 200, 42
PASSES = 8
SKIP_ROWS = 100_000
HOLDOUT_ROWS = 50_000
SCALES = {"k62": 2.773456, "k400": 1.0 / math.log(10.0)}


def _rss_mib() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def read_rows(dataset_dir: Path, limit: int) -> List[PositionRecord]:
    """The first `limit` rows of the dataset, in file order, without reading the rest."""
    require_mover_relative_stage1(dataset_dir)
    provider = TextDatasetProvider(directory=dataset_dir, identifier=dataset_dir.name, source_ref=dataset_dir.name)
    rows: List[PositionRecord] = []
    for shard in provider.shards():
        for record in provider.positions(shard):
            rows.append(record)
            if len(rows) >= limit:
                return rows
    return rows


# Every dataset an earlier net was trained on (the labels differ between these, the positions are what matter).
HISTORICAL_DATASETS = (
    ("stage1-lichess", "text"), ("stage1-lichess-100k", "text"), ("stage1-lichess-filtered", "text"),
    ("stage1-lichess-mover-relative-v2", "text"), ("stage1-lichess-100k-mover-relative-v2", "text"),
    # The unversioned stage2-quiet-sf and stage2-quiet-sf-wdl directories hold the same 20,000 positions in the old
    # text shard layout, which the provider can no longer read (checked once: same positions, same order).
    ("stage2-quiet-sf-v1", "stockfish"), ("stage2-quiet-sf-wdl-v1", "stockfish"),
)


def historical_keys(datasets_root: Path) -> frozenset:
    """Position keys of every dataset in HISTORICAL_DATASETS. A missing dataset is an error, never a silent gap."""
    keys = set()
    for name, kind in HISTORICAL_DATASETS:
        directory = datasets_root / name
        if not directory.is_dir():
            raise SystemExit(f"historical dataset {name} not found under {datasets_root.name}; cannot build a clean holdout")
        provider = (TextDatasetProvider if kind == "text" else StockfishLabeledProvider)(
            directory=directory, identifier=name, source_ref=name)
        for shard in provider.shards():
            keys.update(position_key(r.fen) for r in provider.positions(shard))
    return frozenset(keys)


def common_holdout(rows: List[PositionRecord], excluded: frozenset = frozenset()) -> Tuple[List[PositionRecord], dict]:
    """The SKIP_ROWS..SKIP_ROWS+HOLDOUT_ROWS block, minus positions an earlier net trained on and minus repeats."""
    block = rows[SKIP_ROWS:SKIP_ROWS + HOLDOUT_ROWS]
    holdout: List[PositionRecord] = []
    seen = set()
    historical = repeats = 0
    for record in block:
        key = position_key(record.fen)
        if key in excluded:
            historical += 1
        elif key in seen:
            repeats += 1
        else:
            seen.add(key)
            holdout.append(record)
    return holdout, {"holdout_block_rows": len(block), "holdout_dropped_historical": historical,
                     "holdout_dropped_repeats": repeats}


def split(rows: List[PositionRecord], size: int, excluded: frozenset = frozenset()) -> Tuple[List[PositionRecord], List[PositionRecord], dict]:
    """(holdout, training, counts). The first SKIP_ROWS rows are unused. Training is the next `size` unique rows after
    the holdout block. Every position of that block, kept or dropped, is kept out of training."""
    start = SKIP_ROWS + HOLDOUT_ROWS
    if len(rows) < start + 1:
        raise SystemExit(f"need more than {start} rows, have {len(rows)}")
    holdout, holdout_counts = common_holdout(rows, excluded)
    seen = {position_key(r.fen) for r in rows[SKIP_ROWS:start]}
    train_rows: List[PositionRecord] = []
    skipped = 0
    for record in rows[start:]:
        key = position_key(record.fen)
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        train_rows.append(record)
        if len(train_rows) == size:
            break
    if len(train_rows) < size:
        raise SystemExit(f"only {len(train_rows)} unique training rows available for size {size}")
    return holdout, train_rows, {"holdout_rows": len(holdout), **holdout_counts, "train_rows": len(train_rows),
                                 "duplicates_skipped": skipped}


def holdout_sha256(holdout: List[PositionRecord]) -> str:
    text = "\n".join(f"{r.fen}|{r.label.eval_cp}|{r.label.eval_mate}" for r in holdout)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def config(k: float, steps: int, lr_schedule: str = "cosine", seed: int = SEED) -> TrainingConfig:
    """The ladder recipe. `lr_schedule="constant"` is the original E-3 schedule (a flat lr and no warmup). `seed` is the
    training seed (initial weights and batch order); the data split keeps SEED."""
    return TrainingConfig(hidden_width=HIDDEN_WIDTH, qa=QA, qb=QB, output_scale=OUTPUT_SCALE, k=k,
                          learning_rate=LEARNING_RATE, seed=seed, steps=steps, batch_size=BATCH_SIZE,
                          lr_schedule=lr_schedule, warmup_steps=WARMUP_STEPS if lr_schedule == "cosine" else 0)


def arm_steps(size: int) -> int:
    return math.ceil(PASSES * size / BATCH_SIZE)


def trainer_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def cmd_measure(args: argparse.Namespace) -> int:
    rss_start = _rss_mib()
    t0 = time.perf_counter()
    rows = read_rows(args.dataset_dir, SKIP_ROWS + HOLDOUT_ROWS + args.rows + 10_000)
    holdout, train_rows, counts = split(rows, args.rows, historical_keys(args.datasets_root))
    load_seconds = time.perf_counter() - t0
    rss_loaded = _rss_mib()
    scratch = Path(args.scratch)
    scratch.mkdir(parents=True, exist_ok=False)
    t1 = time.perf_counter()
    device = resolve_device(args.device)
    train(config(SCALES["k62"], args.steps), train_rows, scratch / "measure.pt", log_interval=max(1, args.steps),
          device=str(device))
    train_seconds = time.perf_counter() - t1
    per_row_kib = (rss_loaded - rss_start) * 1024.0 / max(1, len(rows))
    record = {
        "rows_loaded": len(rows), "arm_rows": args.rows, "steps": args.steps, "batch_size": BATCH_SIZE, **counts,
        "load_seconds": round(load_seconds, 2), "train_seconds": round(train_seconds, 2),
        "samples_per_second": round(args.steps * BATCH_SIZE / train_seconds, 1),
        "rss_start_mib": round(rss_start, 1), "rss_after_load_mib": round(rss_loaded, 1),
        "rss_peak_mib": round(_rss_mib(), 1), "loader_kib_per_row": round(per_row_kib, 3),
        "extrapolated_loader_rss_mib_at_5_05m_rows": round(rss_start + per_row_kib * 5_050_000 / 1024.0, 0),
        "torch": torch.__version__, "torch_threads": torch.get_num_threads(), "device": str(device),
        "cuda_available": torch.cuda.is_available(),
    }
    if device.type == "cuda":
        record["gpu"] = torch.cuda.get_device_name(0)
        record["vram_peak_allocated_mib"] = round(torch.cuda.max_memory_allocated() / 2**20, 1)
        record["vram_peak_reserved_mib"] = round(torch.cuda.max_memory_reserved() / 2**20, 1)
    print(json.dumps(record, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(record, indent=2) + "\n", encoding="ascii")
    return 0


def cmd_train_arm(args: argparse.Namespace) -> int:
    out: Path = args.output_dir
    if out.exists():
        raise SystemExit(f"{out.name} already exists; refusing to overwrite an arm")
    rows = read_rows(args.dataset_dir, SKIP_ROWS + HOLDOUT_ROWS + args.size + 100_000)
    excluded = historical_keys(args.datasets_root)
    holdout, train_rows, counts = split(rows, args.size, excluded)
    manifest = json.loads((args.dataset_dir / "manifest.json").read_text(encoding="ascii"))
    return _train_and_record(out, train_rows, holdout, counts, args.scale, args.device,
                             manifest.get("dataset_identifier"), manifest.get("output_sha256"))


def _train_and_record(out: Path, train_rows: List[PositionRecord], holdout: List[PositionRecord], counts: dict, scale: str,
                      device_name: str, dataset_identifier, dataset_sha256, steps: int = 0, lr_schedule: str = "cosine",
                      seed: int = SEED) -> int:
    """The ladder recipe on `train_rows` (fixed passes, so steps follow the row count unless `steps` is given), then
    diagnostics and the arm record. `lr_schedule` and `steps` exist for the one-factor recipe arms."""
    k = SCALES[scale]
    out.mkdir(parents=True)
    steps = steps or arm_steps(len(train_rows))
    device = resolve_device(device_name)
    result = train(config(k, steps, lr_schedule, seed), train_rows, out / "checkpoint.pt", held_out_records=holdout, log_interval=1000,
                   device=str(device))
    final = result["diagnostics"][-1]
    (out / "diagnostics.json").write_text(
        json.dumps([dataclasses.asdict(d) for d in result["diagnostics"]], indent=1) + "\n", encoding="ascii")
    first_nonfinite = next((i for i, v in enumerate(result["losses"]) if not math.isfinite(v)), None)
    record = {"arm_size": len(train_rows), "scale": scale, "k": k, "passes": round(steps * BATCH_SIZE / len(train_rows), 2),
              "steps": steps, "batch_size": BATCH_SIZE, "learning_rate": LEARNING_RATE,
              "warmup_steps": WARMUP_STEPS if lr_schedule == "cosine" else 0,
              "lr_schedule": lr_schedule, "seed": seed, **counts, "holdout_sha256": holdout_sha256(holdout),
              "device": str(device), "first_nonfinite_step": first_nonfinite,
              "dataset_identifier": dataset_identifier, "dataset_sha256": dataset_sha256,
              "trainer_commit": trainer_commit(),
              "final_held_out_correlation": final.held_out_correlation, "final_held_out_rmse_cp": final.held_out_rmse,
              "final_held_out_bias_cp": final.held_out_bias}
    (out / "arm-record.json").write_text(json.dumps(record, indent=2) + "\n", encoding="ascii")
    print(json.dumps(record, indent=2))
    return 0


def cmd_train_mixed(args: argparse.Namespace) -> int:
    """Data-ablation arm C: the original mixed E-3 corpus (20k Lichess plus 20k Stockfish quiet, the same 36,000 training
    rows the control used) under the ladder recipe, scored on the common clean holdout of `dataset_dir`."""
    from scripts.train_candidate_net import combine_and_split

    out: Path = args.output_dir
    if out.exists():
        raise SystemExit(f"{out.name} already exists; refusing to overwrite an arm")
    rows = read_rows(args.dataset_dir, SKIP_ROWS + HOLDOUT_ROWS)
    holdout, counts = common_holdout(rows, historical_keys(args.datasets_root))
    train_rows, _held_out, _composition = combine_and_split(
        args.datasets_root / "stage1-lichess-mover-relative-v2", args.datasets_root / "stage2-quiet-sf-v1", SEED, drop_duplicates=True)
    overlap = {position_key(r.fen) for r in train_rows} & {position_key(r.fen) for r in holdout}
    if overlap:
        raise SystemExit(f"{len(overlap)} mixed-corpus training positions are in the holdout; the holdout is not clean")
    return _train_and_record(out, train_rows, holdout, {"holdout_rows": len(holdout), **counts, "train_rows": len(train_rows)},
                             args.scale, args.device, "e3-mixed-original-20k-lichess-plus-20k-stockfish-quiet", None,
                             steps=args.steps, lr_schedule=args.lr_schedule, seed=args.seed)


def cmd_eval(args: argparse.Namespace) -> int:
    rows = read_rows(args.dataset_dir, SKIP_ROWS + HOLDOUT_ROWS)
    holdout, _ = common_holdout(rows, historical_keys(args.datasets_root))
    checkpoint = torch.load(args.checkpoint, weights_only=False)
    model = NnueNet(HIDDEN_WIDTH, QA, QB, OUTPUT_SCALE)
    model.load_state_dict(checkpoint["model_state_dict"])
    report = evaluate_held_out(model, holdout, args.k)
    print(json.dumps({"holdout_sha256": holdout_sha256(holdout), "k": args.k, "report": str(report)}, indent=2))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    m = sub.add_parser("measure")
    m.add_argument("dataset_dir", type=Path)
    m.add_argument("--rows", type=int, default=100_000)
    m.add_argument("--steps", type=int, default=2000)
    m.add_argument("--scratch", required=True, help="a new directory for the throw-away checkpoint")
    m.add_argument("--device", default="cpu", choices=["auto", "cuda", "cpu"],
                   help="cpu (default, fastest at batch 256), cuda, or auto (CUDA when available)")
    m.add_argument("--out", default=None)
    m.set_defaults(func=cmd_measure)
    t = sub.add_parser("train-arm")
    t.add_argument("dataset_dir", type=Path)
    t.add_argument("output_dir", type=Path)
    t.add_argument("--size", type=int, required=True)
    t.add_argument("--scale", choices=sorted(SCALES), required=True)
    t.add_argument("--device", default="cpu", choices=["auto", "cuda", "cpu"],
                   help="cpu (default, fastest at batch 256), cuda, or auto (CUDA when available)")
    t.set_defaults(func=cmd_train_arm)
    x = sub.add_parser("train-mixed", help="ablation arm C: the original mixed E-3 corpus under the ladder recipe")
    x.add_argument("dataset_dir", type=Path, help="the ladder dataset that supplies the common clean holdout")
    x.add_argument("output_dir", type=Path)
    x.add_argument("--scale", choices=sorted(SCALES), required=True)
    x.add_argument("--device", default="cpu", choices=["auto", "cuda", "cpu"])
    x.add_argument("--lr-schedule", choices=["cosine", "constant"], default="cosine",
                   help="cosine is the ladder (with a 200 step warmup), constant is the original E-3 schedule")
    x.add_argument("--steps", type=int, default=0, help="a fixed step count (the E-3 control used 2000); 0 keeps the ladder's 8 passes")
    x.add_argument("--seed", type=int, default=SEED,
                   help="training seed (initial weights and batch order) for a matched-seed repeat; the data split stays at 42")
    x.set_defaults(func=cmd_train_mixed)
    e = sub.add_parser("eval")
    e.add_argument("dataset_dir", type=Path)
    e.add_argument("checkpoint", type=Path)
    e.add_argument("--k", type=float, required=True)
    e.set_defaults(func=cmd_eval)
    for p in (m, t, x, e):
        p.add_argument("--datasets-root", type=Path, default=Path("outputs/datasets"),
                       help="where the historical datasets live, for the clean holdout")
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
