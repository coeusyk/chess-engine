# Empyrean I

Vex's first own NNUE network and the default evaluator from v0.11.0 on. In v0.9.0 and v0.10.0 it was optional and used only when a UCI client set `EvalType` to `NNUE`. `EvalType=Classical` selects the hand-written evaluation.

Copyright (c) 2026 Yash Karecha (coeusyk). Distributed under the GNU General Public License, version 3, like Vex (`LICENSE` at the repository root).

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `empyrean-1.nnue` | 394,828 | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` | The inference network Vex loads. Stored name `vex-own-1`, output scale 444. |
| `raw.bin` | 789,508 | `a99560360f6d9f3305dfffd7f65951f94fb949fc4fb982347dffc32bff7dee27` | The float weights of the final training checkpoint, the form further training starts from. |

`sha256sum -c SHA256SUMS` in this folder checks both files. Neither file may change: a different network is a new network with its own name and folder.

## How they relate

The network is `(768 -> 256) x 2 -> 1` with clipped ReLU, trained with the bullet trainer at commit `d8a6bee2654fa47c2ac826a5562d72287d703016`. `raw.bin` holds the 197,377 32-bit floats of its four tensors (first layer weights and biases, output weights and bias) in bullet's checkpoint layout at that commit. bullet quantised them (first layer by 255, output weights by 64, output bias by 255 x 64) into `quantised.bin`, and `convert.py` re-encoded that file, with the weights unchanged, as `empyrean-1.nnue` with Vex's header and the fitted output scale.

The programs, settings and pinned inputs that produced both files are in `docs/engineering/investigations/2026-12-17-first-own-network-data/`. Training again does not reproduce the same weights, because GPU training is not bit-repeatable. The identity record, the training recipe and the attribution are in `docs/architecture/research/nnue/empyrean-1.md`.

Not published: the optimiser state, the intermediate checkpoints and the training data. The data is the public CC0 dataset `Lichess/chess-position-evaluations` at revision `8c5285259fdbf3218bf2582de9775dd1378f520b`, which `fetch.py` downloads and checks file by file.

## Building a jar with it

```
mvn -pl engine-uci -am package -DskipTests
```

Every jar carries the network. Packaging `engine-uci` fails when this folder has no `empyrean-1.nnue` or one whose SHA-256 is not the one above. Compiling does not need the file, and neither do the other modules. The tests of `engine-uci` that load the network do. `-Dvex.networkDir=DIR` takes the same file from another folder, which must be an absolute path. An engine whose network is missing or changed ends with status 2 and says what to do, and never plays Classical in its place.
