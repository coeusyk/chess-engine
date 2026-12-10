# Release 0.8.0 time to depth against the published 0.7.0 (2026-12-09)

Paired native Windows `--bench` of the 0.8.0 release candidate jar against the published 0.7.0 jar: 31 positions, depth 13, one thread, Hash 16, 7 alternating rounds, run by `tools/native-bench-pairs.ps1` (SHA-256 `050b6b9b...cd676`) through `gate.ps1` and judged by `tools/bench_gate.py --reference v070 --candidate v080 runs.json`.

| Jar | SHA-256 | Nodes | Median time (ms) | Median NPS |
|---|---|---|---|---|
| v070, the published 0.7.0 release asset | `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e` | 4,466,430 | 15,518 | 287,822 |
| v080, `engine-uci-0.8.0.jar` built from `release/0.8.0-prep` | `f4ba4907cc693dce9d34bd2ab64acedde9e49c9370a8ed6b2364482c0e45ec1f` | 4,439,253 | 10,010 | 443,481 |

Paired time ratios v080/v070 per round: 0.633, 0.658, 0.632, 0.660, 0.642, 0.650, 0.664. Median 0.650, so the release candidate reaches depth 13 1.54 times as fast. `bench_gate.py` verdict PASS. The node counts differ by 0.6 percent because of the PV node change (#453), so this is time to depth on slightly different trees and NPS is a diagnostic. The preflight found 6.8 percent mean CPU and 14,228 MiB free against the 4,096 MiB benchmark floor. Cute Chess and every engine were closed during the run.

The 804 class files of the 0.8.0 jar are identical to those of the jar that passed the cumulative SPRT (`fd708479...63ee`, develop `c2ea26d`); only the version metadata differs.

| File | SHA-256 |
|---|---|
| gate.ps1 | `05c22c6491186afa7c060e60974a429617ebe9088d5fc5af439c8575796e2bb4` |
| jar-sha256.json | `a3b4840b374137f747793cdffd3fe46ce4a3979e69e2502e52f72ee8ded3dbee` |
| preflight.json | `22dffd09e88eea8e0a89dd05caad8d32614f6034f78d91919e86aab202ec5815` |
| raw-runs.txt | `249077f86b83265c791f230d6fdddeb94f2f9c6b941b937394485f70047c240a` |
| runs.json | `27ce64f8c38c458819cbd9eb40e0b23f2f4dd7052fb6cf69447dee9bc9354c3c` |
| summary.json | `b2a43b378dfcb421d25a7b17dd884149250077096db90fb6d991ebd657973263` |
| variants.json | `0b30b932b361bcf5ecc931d1dc3cb08d2d1cd23888608fc4efd88b136a03e3fd` |
