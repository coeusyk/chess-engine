# Native time-to-depth gate of the search parameter exposure (#409, PR #452)

One native Windows session on 2026-12-08: production `--bench`, 31 positions, depth 13, 7 paired rounds with the order rotated, run by `tools/native-bench-pairs.ps1` through `gate.ps1` (which refuses to start unless both jars match the hashes below) and judged by `tools/bench_gate.py`. Preflight: mean CPU 6.2 percent, 6,131 MiB free, against the limits of 15 percent and 4,096 MiB.

| Build | Source | Jar SHA-256 |
|---|---|---|
| develop | 4b922f5 | `03f62994c10b8d2d5ad1a53ecc34e9fa51e7daaab1b84d2a3d5f5f89f0834951` |
| params | 68378d7 (this branch, no override file) | `8e7832f2ec75a67101c0e599469083c93e5832ab60eba8baef865d9d77d9c6ab` |

Result: both builds searched 4,466,430 nodes in every round. Paired time ratios (params over develop) per round were 1.021, 1.003, 1.013, 0.968, 0.959, 0.898 and 0.980; median 0.980, verdict PASS (warn above 1.03, fail above 1.05). Median NPS 437,156 for develop and 439,393 for params, paired NPS ratio 1.005. Moving the 21 constants from static finals into per-Searcher final fields shows no measurable cost on this gate.

| File | SHA-256 |
|---|---|
| gate.ps1 | `7d8e9921d26fde855b9064e4c8aae288543190f6675fc08440643af753215750` |
| jar-sha256.json | `12ed17d27ae5f3a5e2798d44cc15cec7bcbb4c55a478de0fccba5bba69a7af91` |
| preflight.json | `bf0e4bb872a34f1201b3243713aa85a37225ce5ed7b5190a7e908d65b4e69490` |
| raw-runs.txt | `2d7d9c308fc45bcebc48c50598b4d9ad50e26907bc256b7e649f196ecf5a0850` |
| runs.json | `e1a152ac64f71532d971b4f03acdaf0d3424e22d5a2dbe57ca5c135fa8f76b88` |
| summary.json | `bb6c711c39e045b1d48b9b1a793f2c7e2b923487df6d0c435683e6e1eab3542a` |
| variants.json | `53aa5b4b8c86a4f0b9faa2096456e228a21195dc58a6167fae70e19e42f60dba` |
