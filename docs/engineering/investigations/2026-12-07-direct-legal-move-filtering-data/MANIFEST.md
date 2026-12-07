# Direct Legal Move Filtering: native evidence manifest

Native Windows measurement of the direct legal move filtering change (Flux, #400; historically B2b) against develop, run on 2026-12-07. The host setup is the one in `docs/engineering/investigations/2026-12-07-flux-baseline-and-candidates-data/MANIFEST.md`: Ryzen 7 7700X, Zulu 21.0.10+7-LTS, no JVM argument beyond `--add-modules jdk.incubator.vector`.

## Binaries

| Variant | Source | Jar SHA-256 |
|---|---|---|
| develop | develop bc9fd94 | `2919d20a2f49d1bc8d03d852f5bd9e722f680a858ee8729d2bbda6c75aedb5ab` |
| legality | commit aa3e266, whose main sources equal those of 8e697e2 (8e697e2 changes only `MovesGeneratorLegalityTest`) | `5919cf1176d9962a12dc91519c1bede2c9d7b6e6f6d023f272faae7adcd1a798` |

Both are local Maven builds. A rebuild is not expected to reproduce the hashes byte for byte.

## Committed here

| File | Bytes | SHA-256 | What it is |
|---|---|---|---|
| `runs.json` | 2084 | `56bddf47f436e136e14469996806cb6f7de6129f7563d58c6d9a42922de8ed83` | 7 alternating rounds of `--bench`, depth 13 |
| `preflight.json` | 109 | `26a2b4ac0c516e377bd59fed6665816d5777fc737b86b6c140d3df5c462ea46d` | host check before the rounds |
| `variants-legality.json` | 117 | `93be1cc330c35bfb64a4cb8398fa1d48cc3d4c3f56f5d0f66f92f4432d7113cf` | variant list for `tools/native-bench-pairs.ps1` |
| `legality.ps1` | 719 | `a2c2301531b7c544700b44e3b6d155c09735573c2440a71930ef61fedaa4542b` | the session driver |
| `timed-runs.json` | 3148 | `048698721810a67095c575419060276cfecce69a2af6a10f8408692a36a6f1ab` | 7 rounds of fixed depth 13 on the timed path, develop, firstsearch and legality rotated |
| `timed-preflight.json` | 109 | `bb4eec273a71d51f46f5de199762a81330d6fb0b2072c22c10cee0e2147f6aba` | host check before the timed rounds |

The two timed files come from the session of the first-iteration time limit fix (PR #427, issue #424), which ran the legality jar beside the develop jar and the jar of that fix. They are copies of the records in `docs/engineering/investigations/2026-12-07-first-iteration-time-limit-data/` on that branch, where the driver (`firstsearch.ps1`, `TimedDepth.java`) and the jar hashes are kept. The develop and legality jars of that session have the same SHA-256 as the two jars in the table above, so the timed path was measured on the same binaries.

The JFR recordings are not committed: `develop.jfr` is `36895d9faa2a1a8cef10846f3ed46c47699f58044701ca72403b7d646d0c5513` and `legality.jfr` is `eca0a006a03f9b2b87626369018434f672fc4a75969b2621a57ec6328fde672d`. They were made with `flux.ps1 -Mode jfr` from the Flux evidence folder.

## Results

The preflight read 9.3 percent CPU and 9,905 MiB free, against the gate of 15 percent and the documented benchmark floor of 4,096 MiB. Both builds searched 4,466,430 nodes in every round.

| | Median time ms | Min | Max | Median NPS | NPS range |
|---|---|---|---|---|---|
| develop | 14,756 | 14,421 | 17,066 | 302,686 | 261,715 to 309,717 |
| legality | 12,836 | 12,286 | 13,955 | 347,961 | 320,059 to 363,538 |

Median paired time ratio 0.854, with per-round ratios 0.854, 0.852, 0.859, 0.859, 0.890, 0.818 and 0.811. `tools/bench_gate.py` gives PASS with the same nodes. The median paired NPS ratio is 1.171 (1.123 to 1.233). The two lowest ratios come from rounds 6 and 7, where develop took 17,060 and 17,066 ms against 14,421 to 15,617 ms in the other rounds, and the candidate was also slower in those rounds (13,955 and 13,837 ms). The median is the figure to use.

### Timed path

Fixed depth 13 under a one hour movetime, so the time manager exists and the clock is polled but never expires. 7 rounds, three builds rotated (develop, legality and the jar of PR #427), 4,466,430 nodes in every run. The preflight read 7.7 percent CPU and 9,260 MiB free.

| | Median time ms | Min | Max | Median NPS | NPS range |
|---|---|---|---|---|---|
| develop | 12,871 | 12,646 | 13,777 | 347,015 | 324,195 to 353,189 |
| legality | 10,836 | 10,630 | 11,185 | 412,184 | 399,323 to 420,172 |

Median paired time ratio 0.838, with per-round ratios 0.833, 0.853, 0.826, 0.838, 0.855, 0.787 and 0.841 (0.787 to 0.855). `tools/bench_gate.py` gives PASS with the same nodes. The median paired NPS ratio is 1.194 (1.169 to 1.271).

### Profile

Inclusive share of execution samples (1,171 for develop, 975 for legality), read with the method of `jfr_report.py`:

| Method | develop | legality |
|---|---|---|
| `MovesGenerator.generate` | 23.6 | 12.7 |
| `MovesGenerator.filterLegal` | 17.7 | 7.1 |
| `Board.makeMove` | 22.5 | 16.1 |
| `Board.unmakeMove` | 9.8 | 8.0 |
| make and unmake called from `filterLegal` | 13.7 | below 1.2 |
| make and unmake called from SEE | 12.3 | 13.2 |

## Reproduce

Put the two jars as `vex-develop.jar` and `vex-legality.jar` in a folder with `legality.ps1`, `tools/native-bench-pairs.ps1`, and `flux.ps1`, `corpus.txt` and `jfr_report.py` as described in the Flux evidence manifest, then run `legality.ps1` and `python tools/bench_gate.py gate/runs.json --reference develop --candidate legality`.
