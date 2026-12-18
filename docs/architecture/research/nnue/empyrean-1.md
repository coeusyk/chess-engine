# Empyrean I

Empyrean is the family of neural networks made for Vex. Empyrean I is its first generation and the first network trained by this project that beats the Classical evaluator. The owner chose the name on 2026-12-18. The work belongs to the Synapse initiative (#405).

## Identity

| | |
|---|---|
| Name | Empyrean I |
| File name | `empyrean-1.nnue` |
| SHA-256 | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| Size | 394,828 bytes |
| Name during the experiment | `vex-own-1` (file `vex-own-1.nnue`, checkpoint `vex1-40`, opponent `NEW` in the match) |
| Shape | (768 to 256) x 2 to 1, clipped ReLU, QA 255, QB 64, output scale 444, VNUE container version 1 |
| Trained | 2026-12-17, one run, last checkpoint |

`empyrean-1.nnue` and `vex-own-1.nnue` are the same file, byte for byte. Frozen plans, manifests, logs and PGNs keep the experimental name, because changing them would break their checksums.

The name `vex-own-1` is also stored inside the file, so the engine prints `NNUE network loaded: vex-own-1`. Changing it would change the checksum that the match evidence is tied to. It stays as it is, and the checksum identifies the network.

## What is established

| Claim | Evidence |
|---|---|
| Vex can use a good network | A borrowed network (Leorik 3.0) beat Classical by 446 Elo (394 to 517), `docs/engineering/investigations/2026-12-17-playing-strength-direction.md` |
| Vex can train one | Empyrean I beat Classical by 312 Elo (270 to 362) in 400 games at 5+0.05 and passed both offline gates, `docs/engineering/investigations/2026-12-17-first-own-network.md` |
| Its offline error is lower than that of the borrowed network | 19,050 against 20,123 without a search, 10,501 against 10,994 after 10,000 nodes. Every score is in the two `offline-scores.zip` files |

Not established: strength against other engines, strength at longer time controls or with several threads, behaviour on current develop (the match used the v0.8.1 jar), and whether the recipe or the shape is close to the best possible. Nothing was varied. The two matches are separate and do not rank the two networks. Classical is still the default evaluator.

## Training another network this way

Training again does not give the same weights. GPU runs with one seed and one file differ, so a new network needs its own gates and its own match. The exact Empyrean I can only be copied, never recomputed.

The programs are in `docs/engineering/investigations/2026-12-17-first-own-network-data/`. Needed: an NVIDIA GPU with 8 GB, about 60 GB of disk, Rust 1.95, Python with numpy, torch and pyarrow, and Java 21.

1. `fetch.py DIR` downloads the pinned revision of the Lichess evaluations (44 GB) and checks every file.
2. Unpack the four CUDA archives listed in `run/environment.json` into one folder, set `CUDA_PATH` to it, and build `vexnet/` with `cargo build -r --features cuda`. `Cargo.lock` pins bullet and every dependency. `cargo test -r --features cuda` checks orientation, filters and keys.
3. `prepare-data.sh` filters, removes duplicates, splits and shuffles (4 minutes, 12 GB of memory is enough). The output does not depend on the number of threads or the order of the files, so `train.bf` should have the SHA-256 in `data/SHA256SUMS`.
4. `run.py ... 40 6104 12` trains under its limits (8 minutes on an RTX 4060).
5. `qualify.sh` converts the last checkpoint, checks it against an independent calculation and against full rebuilds, fits the output scale on the holdout and freezes the result.
6. `offline-gate.sh` compares it with Classical on the 41,045 labelled positions. These positions are for the final check only. Choosing between networks with them would use them up.

Steps 3 to 6 take under half an hour. The learning rate, width, filters and target are starting points that worked once and were not tuned.

## Preservation

The network, the final checkpoint with its optimiser state, the holdout and training files, the export, all 40 checkpoints and the tools are kept outside the repository. A recovery copy on a second physical disk of the same machine (the Linux files sit on one SSD, and Windows lists the recovery folder's drive on another) holds the network, the final checkpoint with its optimiser state, the calibration records, the data checksums, the scorer build and a git bundle of the trainer at the pinned commit. Both copies of the network were verified against the checksum above.

Both disks are in one computer. Until a copy exists elsewhere, losing that machine loses the network. Publishing or uploading it needs a decision by the owner.
