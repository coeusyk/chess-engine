"""Stage 2 Stockfish labeling driver (issue #199, ADR-007, PRD Section 2 US-5,
`docs/architecture/research/DR-D8-stockfish-labeling-driver.md`).

**Minimal v1 scope (grilled decision, 2026-07-14).** Sequential: one persistent,
single-threaded Stockfish UCI subprocess, driven synchronously, position after
position. No dynamic work-stealing scheduler, no worker pool, no manifest-based
crash-recovery, no circuit breaker -- all real, valuable ideas the Deep Research
report recommends (Sections 5-8, 12, 16), deferred because issue #199's actual
acceptance criteria do not require them: a new `DatasetProvider`, a reproducible
committed config, and shards carrying a dataset identifier. A future PR can add
parallelism/recovery without changing this module's public shape
(`StockfishLabelConfig`, `label_positions`) -- only its internals.

**Position source (grilled decision).** A plain FEN/EPD-line input file, one FEN per
line -- no PGN parsing, no Java<->Python bridge. "Reusing PositionLoader" (issue
#199) is satisfied at the format level (this driver's input is exactly the FEN shape
`PositionLoader.java` already parses, Format 1), not via a new cross-language
bridge that issue #199 doesn't actually require.

**Not-in-check pre-filtering is deliberately NOT implemented here.** The Deep
Research report (Section 10) recommends it as a cheap pre-search structural filter,
but no Python chess-logic library exists in this repository today --
`feature_encoder.py` parses piece placement only, never attack/check detection --
and adding one (e.g. `python-chess`) for a single filter is a real dependency
decision outside this PR's minimal scope. A position source already passed through
quiet/not-in-check extraction upstream satisfies this without the driver re-deriving
it. Recorded as a deferred gap, not a silent omission.

**Determinism.** Every worker (here: the one persistent subprocess) runs Stockfish
with `Threads=1`, non-configurable -- not exposed as a config knob that could
accidentally be changed, since every reproducibility/idempotence claim this driver
makes depends on it (DR-D8 Sections 10, 12, 14).
"""

from __future__ import annotations

import importlib.util as _importlib_util
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from trainer.dataset.mmap_shard import write_shard
from trainer.contracts import PositionLabel, PositionMetadata, PositionRecord, ShardRef
from trainer.export.exporter import _atomic_write
from trainer.reproducibility.experiment_metadata import _trainer_commit


def _load_shared_uci_driver():
    driver_path = Path(__file__).resolve().parents[2] / "tools" / "uci_driver.py"
    spec = _importlib_util.spec_from_file_location("vex_tools_uci_driver", driver_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Missing shared UCI driver at {driver_path}")
    module = _importlib_util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_uci_driver = _load_shared_uci_driver()
_UCI_STARTUP_TIMEOUT_SECONDS = _uci_driver._UCI_STARTUP_TIMEOUT_SECONDS
EngineTimeoutError = _uci_driver.EngineTimeoutError
EngineProtocolError = _uci_driver.EngineProtocolError
StockfishLabelConfig = _uci_driver.StockfishLabelConfig
LabelResult = _uci_driver.LabelResult
_resolve_engine_path = _uci_driver._resolve_engine_path
UciEngine = _uci_driver.UciEngine


def _read_fens(input_path: Path) -> Iterator[str]:
    """Streams FEN lines one at a time -- never materializes the full input file
    in memory (DR-D8 Section 13's streaming discipline)."""
    with open(input_path, "r", encoding="ascii") as f:
        for line in f:
            fen = line.strip()
            if fen:
                yield fen


@dataclass(frozen=True)
class LabelingRunResult:
    shard: ShardRef
    labeled_count: int
    skipped_count: int
    manifest_path: Path


def label_positions(config: StockfishLabelConfig, input_path: Path, output_dir: Path,
                     dataset_identifier: str) -> LabelingRunResult:
    """Runs the full Reader -> Labeler -> Writer pipeline (DR-D8 Section 7, scaled to
    this PR's minimal sequential scope) over every FEN in `input_path`, writing one
    shard plus a provenance manifest into `output_dir`.

    A position that times out or produces unparseable engine output is logged and
    skipped, not fatal to the run -- this v1 has no circuit breaker (DR-D8 Section
    12's future-work item), so a persistently broken engine will skip every position
    rather than aborting; that gap is accepted for this PR's minimal scope and is not
    silently hidden (`skipped_count` surfaces it in the manifest).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    # A one-element holder, not a bare local, because a timeout must replace the
    # engine outright (see _records below) -- the aborted search is still running
    # inside the old subprocess (UCI has no defined recovery for "a new position/go
    # arrives while the previous go's bestmove never came"), so reusing it would
    # silently attribute a later position's stale info/bestmove lines to the wrong
    # query. Confirmed empirically against real Stockfish before this fix: a second
    # evaluate() call on the same engine after a timeout hung for the full next
    # timeout window instead of returning a fresh result.
    engine_holder = [UciEngine(config.engine_path)]
    engine_holder[0].start()  # self-cleaning on failure -- see UciEngine.start()'s docstring
    # Captured once, up front -- invariant across any respawn triggered below, since
    # every respawned engine points at the same config.engine_path.
    engine_uci_id = engine_holder[0].uci_id_name
    engine_binary_sha256 = engine_holder[0].engine_binary_sha256

    labeled_count = 0
    skipped_count = 0

    def _records() -> Iterator[PositionRecord]:
        nonlocal labeled_count, skipped_count
        for fen in _read_fens(input_path):
            try:
                result = engine_holder[0].evaluate(fen, config)
            except EngineTimeoutError as exc:
                # Only a timeout leaves the subprocess in an unknown, possibly-still-
                # searching state that requires a full respawn (see the holder comment
                # above). A protocol error (below) means bestmove *did* arrive cleanly
                # -- the process is provably idle and safe to reuse; respawning it too
                # would be correct but wasteful (architecture-review finding).
                skipped_count += 1
                print(f"[stockfish_label] skipping {fen!r}: {exc}")
                engine_holder[0].close()
                engine_holder[0] = UciEngine(config.engine_path)
                engine_holder[0].start()
                continue
            except EngineProtocolError as exc:
                skipped_count += 1
                print(f"[stockfish_label] skipping {fen!r}: {exc}")
                continue
            labeled_count += 1
            yield PositionRecord(
                fen=fen,
                label=PositionLabel(eval_cp=result.eval_cp, eval_mate=result.eval_mate),
                metadata=PositionMetadata(search_depth=result.search_depth, search_nodes=result.search_nodes),
            )

    shard_path = output_dir / "shard-0.bin"
    try:
        shard = write_shard(_records(), shard_path)
    finally:
        engine_holder[0].close()

    manifest_path = output_dir / "manifest.json"
    manifest = {
        "dataset_identifier": dataset_identifier,
        "stage": "sf-labeled",
        "engine_path": str(config.engine_path),
        "engine_uci_id": engine_uci_id,
        "engine_binary_sha256": engine_binary_sha256,
        "search_policy": {"nodes": config.nodes, "depth": config.depth, "threads": 1},
        "timeout_seconds": config.timeout_seconds,
        "trainer_commit": _trainer_commit(),
        "created_at_epoch_seconds": int(time.time()),
        "labeled_count": labeled_count,
        "skipped_count": skipped_count,
    }
    _atomic_write(manifest_path, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))

    return LabelingRunResult(shard=shard, labeled_count=labeled_count, skipped_count=skipped_count,
                              manifest_path=manifest_path)


def main() -> int:
    """CLI entry point: `python -m scripts.stockfish_label <config.json> <input.fen> <output_dir> <dataset_id>`."""
    if len(sys.argv) != 5:
        print("usage: stockfish_label.py <config.json> <input.fen> <output_dir> <dataset_id>")
        return 1
    config_path, input_path, output_dir, dataset_identifier = (Path(sys.argv[1]), Path(sys.argv[2]),
                                                                 Path(sys.argv[3]), sys.argv[4])
    with open(config_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    config = StockfishLabelConfig(engine_path=Path(raw["engine_path"]), nodes=raw.get("nodes"),
                                   depth=raw.get("depth"), timeout_seconds=raw.get("timeout_seconds", 30.0))
    result = label_positions(config, input_path, output_dir, dataset_identifier)
    print(f"labeled {result.labeled_count}, skipped {result.skipped_count} -> {result.shard.locator}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
