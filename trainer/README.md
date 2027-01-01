# Vex NNUE trainer

The Python trainer turns scored chess positions and game records into `.nnue` networks for Vex. It includes dataset acquisition and repair, a PyTorch training loop, fixed-point export, and checks against the Java evaluator. The engine reads the exported network directly. Python, PyTorch, and Stockfish are optional offline tools. See the [engine overview](../docs/architecture/ENGINE_OVERVIEW.md) and the [trainer architecture](../docs/architecture/NNUE_TRAINER_ARCHITECTURE.md).

## Quick start

Install Python 3.11 or newer and [uv](https://docs.astral.sh/uv/). From the repository root, these commands sync the training environment and run the pipeline on the committed [tiny dataset](tests/fixtures/stage1_sample.csv) and [configuration](configs/train-tiny.json).

```sh
cd trainer
uv sync --extra train
uv run --extra train python -m trainer.cli.reproducibility_check
```

The smoke run writes `checkpoint.pt`, a UUID-named `.nnue` file, and its JSON manifest under `trainer/outputs/reproducibility-check-smoke/`. It uses no external dataset or reference engine. Use this fixture to check the pipeline wiring. A playing-strength evaluation needs a trained candidate and controlled engine matches.

The base package uses NumPy. The `train` extra adds PyTorch, `acquire` adds Zstandard for the Lichess dump, and `dev` adds pytest. The [dependency lock](uv.lock) is committed. From `trainer/`, the test command used by [Trainer CI](../.github/workflows/trainer-ci.yml) is:

```sh
uv run --extra dev --extra train --extra acquire pytest tests/ -v -rs
```

CI also sets `REQUIRE_ACQUIRE_TESTS=1` so a missing Zstandard dependency fails collection of the acquisition tests.

## Data and label perspective

[Dataset providers](trainer/contracts/dataset.py) expose shards as position records with a FEN, one or more labels, and optional metadata. Centipawn scores, mate scores, and win/draw/loss targets are all relative to the side to move. For example, a Lichess score of −900 on a Black-to-move FEN becomes +900 at acquisition. The shared text reader preserves the recorded sign so it can also read sources that already use the mover's perspective.

| Stage | Source and output |
| --- | --- |
| 1. Public evaluations | [Lichess acquisition](scripts/acquire_stage1_lichess.py) streams the compressed evaluation dump into a CSV and provenance manifest. It accepts a local dump or URL and normalizes White-relative scores at the source boundary. |
| 2. Reference evaluations | [Stockfish labeling](scripts/stockfish_label.py) accepts a file of FENs and a configuration specifying the executable and exactly one of a fixed depth or node budget. It runs Stockfish single-threaded over UCI and writes binary shards for [`StockfishLabeledProvider`](trainer/dataset/stockfish_provider.py). Use it when you need reference evaluations for a dataset. Existing labeled shards can be read without Stockfish. |
| 3. Self-play | [VSPR ingestion](scripts/selfplay_ingest.py) reads [Vex self-play records](../docs/architecture/research/DR-220-vspr-wire-format.md), validates game and sample data, and writes shards with a manifest. The final game result is scored from each sampled position's side to move. |

To acquire a small Stage 1 dataset from a local Lichess-format dump, run this from `trainer/` and supply the path to your dump. Use a fresh output directory. The script imports shared export helpers, which require the `train` extra as well as `acquire`.

```sh
uv run --extra train --extra acquire python -m scripts.acquire_stage1_lichess outputs/datasets/stage1-lichess-v2 1000 stage1-lichess-v2 --source lichess_db_eval.jsonl.zst
```

The Stage 1 training entry point requires the `mover-relative` manifest marker. Use the [repair tool](scripts/repair_stage1_perspective.py) to create a versioned copy of a legacy White-relative shard while preserving the original. See the [repair and verification record](../docs/engineering/investigations/2026-11-27-stage1-repair-provenance.md).

## Training and checkpoints

The [candidate training script](scripts/train_candidate_net.py) combines Stage 1 and Stage 2, deduplicates positions before a seeded 90/10 split, and trains a width-256 network. It writes the final checkpoint, training diagnostics, the quantized network, and a manifest. This example expects prepared dataset directories. Replace `CALIBRATED_K` with a numeric Texel sigmoid parameter from a calibration run, as described in the [E-3 run record](configs/train-e3-real.md).

```sh
uv run --extra train python -m scripts.train_candidate_net outputs/datasets/stage1-lichess-v2 outputs/datasets/stage2-quiet-sf outputs/candidate --k CALIBRATED_K
```

The reusable [training loop](trainer/model/train.py) batches [sparse piece-square inputs](trainer/encoding/feature_encoder.py) from both player perspectives and fits the [PyTorch model](trainer/model/network.py) with Adam. It records training loss, learning rate, and gradient norm at diagnostic intervals. If supplied, held-out data also yields loss, correlation, RMSE, and bias. The training API also supports outcome targets. WDL-only records require `wdl_lambda=0.0` for a pure outcome objective.

The training API writes a final checkpoint with model and optimizer state, configuration, and experiment metadata. Callers that supply `checkpoint_dir` also get a `step-{step:06d}.pt` at each logged diagnostic point with model state, configuration, step, and the same experiment metadata. The candidate CLI writes the final checkpoint as `checkpoint.pt`.

## Export and validation

[Export](trainer/export/exporter.py) converts model weights through the [canonical network representation](trainer/export/canonical.py) and [quantizer](trainer/quantization/quantizer.py) into Vex's integer inference format. The JSON manifest ties the exported file to its UUID, SHA-256 digest, feature and architecture identifiers, and recorded training and dataset provenance. When held-out positions are available, the candidate workflow records float-versus-quantized score differences as measurements.

The [screening export command](scripts/export_screening_net.py) handles existing checkpoints with experiment metadata. The [screening runbook](../docs/engineering/investigations/2026-11-27-screening-readiness-inventory.md) describes artifact identity, Java loader checks, and the follow-up Stage 0 gates. Export and validation qualify artifacts for further testing. Playing strength is measured in separate matches, as described in the engine overview.

Trainer CI exercises the data contracts, training and export, and cross-language feature and inference parity on shared fixtures. The [reproducibility test](tests/cli/test_reproducibility_check.py) runs the tiny fixture twice and compares the quantized network and controlled export bytes. Independent exports receive fresh UUIDs and timestamps.

## Runners of finished experiments

The runners `phase1_*` to `phase5_*`, `phase_e15_*` and `dr_m1_*` in `scripts/` were removed on 2026-12-30. A research record that says `python -m scripts.<name>` needs a checkout that still has them: `git worktree add <folder> c6a06c81`, the last commit of develop with all of them. They start at once and write into `outputs/`, so an existing `outputs/` folder should not be reused.

## Further reading

- [Trainer architecture and format contracts](../docs/architecture/NNUE_TRAINER_ARCHITECTURE.md)
- [Feature specification](../docs/architecture/feature-spec/v1.json) and [parity corpus](../docs/architecture/feature-spec/parity-corpus-v1.json)
- [PyTorch trainer decision](../docs/adr/ADR-006-self-written-pytorch-trainer.md) and [staged training data decision](../docs/adr/ADR-007-staged-training-data.md)
