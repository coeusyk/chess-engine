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

Not established: strength against other engines, strength at longer time controls or with several threads, behaviour on current develop (the match used the v0.8.1 jar), and whether the recipe or the shape is close to the best possible. Nothing was varied. The two matches are separate and do not rank the two networks. At the time of these results Classical was the default evaluator. Empyrean I became the default on 2027-01-02, after further matches (`dev-entries/phase-26.md`).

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

## Attribution and licences

The network is a set of weights trained by this project. This section records what was used to train it and the licence each source declares, as read from the source itself. It states what the licence texts say and gives no legal opinion.

| Item | Use | What the source says |
|---|---|---|
| Lichess evaluations, Hugging Face dataset `Lichess/chess-position-evaluations`, revision `8c5285259fdbf3218bf2582de9775dd1378f520b` | Training data | The dataset card at that revision declares `license: cc0-1.0`. It describes 416,442,401 positions evaluated with Stockfish at various depths and node counts, "Produced by, and for, the Lichess analysis board, running various flavours of Stockfish within user browsers", as a de-normalized version of the original Lichess evaluations database. `fetch.py` pins the same revision and checks every file. |
| bullet at commit `d8a6bee2654fa47c2ac826a5562d72287d703016` | Trainer, run on the training machine only | `LICENSE` at that commit is the MIT licence, "Copyright (c) 2023 Jamie Whiting", and the workspace `Cargo.toml` declares `license = "MIT"`. Read from a clone of the trainer git bundle in the recovery folder, which matches the commit above. |
| Rust dependencies of the trainer | Training only | Pinned by `Cargo.lock` in `vexnet/`. Their licences were not reviewed. |
| CUDA 13.0 runtime libraries (cudart 13.0.96, nvrtc 13.0.88, cublas 13.1.0.3, crt 13.0.88) | Training only | Four NVIDIA archives listed in `run/environment.json` and in the release manifest `redistrib_13.0.2.json`, which labels each one "CUDA Toolkit". Their terms were not reviewed. |

bullet, its dependencies and the CUDA libraries ran only on the training machine. The repository holds the `vexnet` source and `Cargo.lock`, which name bullet by commit, but no copy of bullet, its dependencies or the CUDA libraries, and no Vex jar contains them.

The plan for the run states that the Leorik network was not used for labels, starting weights, filtering or selection (`docs/superpowers/plans/2026-12-17-first-own-network.md`). The labels come from the Lichess evaluations, and the offline gate scores Empyrean I against Classical only (`offline-gate.sh`). Leorik 3.0 appears in two places. It is the network of the separate earlier match (`2026-12-17-playing-strength-direction.md`), and its offline scores are quoted above as a comparison. The plan also names Leorik and Calvin as earlier projects that trained networks of this shape with bullet. No Leorik weight or output was used for Empyrean I.

The MIT text asks that its copyright and permission notice be included in all copies or substantial portions of the Software, here bullet. bullet is not distributed with Vex. The card for the evaluations declares CC0 1.0 and states no attribution condition. Lichess is credited here as the source of the evaluations. The licence texts read for this section say nothing about trained weights. Whether the weights carry any obligation from the trainer or the data is not settled here and is part of the distribution decision.

`empyrean-1.nnue` (SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`) was trained by this project. It is Copyright (c) 2026 Yash Karecha (coeusyk) and is distributed under the GNU General Public License, version 3, like Vex (`LICENSE`). The owner chose this licence on 2026-12-20, and MIT, proposed earlier, was not approved. No source above conflicts with it. The decision, the attribution in `NOTICE` and the open question about the network's corresponding source are in `docs/engineering/investigations/2026-12-20-empyrean-1-distribution-readiness.md`, section 10.9. From release 0.9.0 the network and `raw.bin`, the float weights of the final checkpoint, are in `networks/empyrean-1/`, and the release jar bundles the network. A Vex jar that bundles it carries it as `nnue/empyrean-1.nnue`, covered by the jar's `META-INF/LICENSE` and `META-INF/NOTICE`.

## Preservation

The network and `raw.bin` are also in `networks/empyrean-1/` from release 0.9.0. The optimiser state, the holdout and training files, the export, all 40 checkpoints and the tools are kept outside the repository. A recovery copy on a second physical disk of the same machine (the Linux files sit on one SSD, and Windows lists the recovery folder's drive on another) holds the network, the final checkpoint with its optimiser state, the calibration records, the data checksums, the scorer build and a git bundle of the trainer at the pinned commit. Both copies of the network were verified against the checksum above.

Both disks are in one computer. Until a copy exists elsewhere, losing that machine loses the network. Publishing or uploading it needs a decision by the owner.

### Recovery bundle

The recovery folder is `empyrean-1` under the `vex-networks` folder in the Windows tools folder. It holds 20 files, 11,227,453 bytes in total. Its top-level `SHA256SUMS` lists all 20 files, and `sha256sum -c` on 2026-12-18 reported OK for every one of them. `SHA256SUMS` itself is the 21st file and has the SHA-256 `3ce87bd9185e254c9a21c7ce01844f6f577e298a64041e6ac18210f4b3c7205f`, so a copy of the folder can be checked against this record as well as against its own manifest. The last check, on 2026-12-20, and the backup procedure are in `docs/engineering/investigations/2026-12-20-empyrean-1-distribution-readiness.md`, section 10.6.

| Part | Files | Bytes |
|---|---|---|
| Network and its records | `empyrean-1.nnue` (394,828), `SHA256SUMS`, `frozen.json`, `calibration.txt`, `parity.txt`, `accumulators.txt` | 397,251 |
| Final checkpoint (`final-checkpoint/`) | `quantised.bin`, `raw.bin`, `accepted.json`, `log.txt`, `console.log`, and `optimiser_state/` with `weights.bin`, `momentum.bin` and `velocity.bin` | 4,028,447 |
| Recipe (`recipe/`) | `bullet-d8a6bee2.bundle` (4,384,245), `scorer-052004a7.jar` (2,359,235), `audit.txt`, `fetch.log`, `tree.json`, `redistrib_13.0.2.json`, `SHA256SUMS` | 6,801,755 |

The network and its checksum are the minimum that keeps Empyrean I usable. The final checkpoint with its optimiser state, the calibration records, the scorer jar and the trainer git bundle keep the training reproducible in kind, meaning the same recipe can be run again, although it will not give the same weights (see above). The whole folder is about 11 MB, so splitting it into tiers saves nothing and the recommendation is to copy it whole.

The top-level check does not use `recipe/SHA256SUMS`, which lists `train.bf` (`05458d8a1db8725358e76bea82c110f6fbe6075f3d747ca1e67fb43bab8fbba3`) and `holdout.bf` (`10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a`). Neither file is in the folder, so `sha256sum -c` run inside `recipe/` reports both as missing. This is expected. `fetch.py` and `prepare-data.sh` rebuild both files from the pinned dataset revision, and the same two checksums are in `data/SHA256SUMS` in the repository. The 44 GB of downloaded evaluations, the other 39 checkpoints and the match records are not in the folder and are not needed to keep the network.

Recommendation: keep one more copy of the whole `empyrean-1` folder off this computer, on storage the owner controls, such as an external drive or a private cloud folder, and run `sha256sum -c SHA256SUMS` on that copy after it is made. The copy should stay private until the distribution terms of the network are decided. Nothing has been copied or uploaded yet.
