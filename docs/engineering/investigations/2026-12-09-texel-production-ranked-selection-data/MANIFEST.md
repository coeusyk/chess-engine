# Evidence: Texel selection ranked on production evaluator MSE (#411, 2026-12-09)

Records of the bounded offline run in `../2026-12-09-texel-production-ranked-selection.md`. `run-provenance.txt` of the run is not kept because it names the corpus by an absolute path; the corpus hashes are listed here instead.

Corpus `classical-2026-12-08`, read only:

| File | SHA-256 |
|---|---|
| `train.epd` | `08021c82461b921a1e165782528deaee2afb75758eb4f611f3a8173f18f21eea` |
| `train.provenance.jsonl` | `16433763722de6079853fe13082e25cbb4be1ad41d92206b3d7c47d9f3aad841` |
| `validation.epd` | `d6157652bbf5743310bbc146e45aac5231d188dd5e14b25d64948e3f1a1b07ef` |

Files of this folder:

| File | SHA-256 |
|---|---|
| `monitor/monitor-summary.json` | `733f4694988415e6b93332d726fdb0ade280d7b9ca22306cec13321b261a872d` |
| `monitor/preflight.json` | `de434f497e11e2f800cd9cd1d946203d2db6a6ba1689493fc8cd56c2893ebe65` |
| `monitor/pressure.jsonl` | `527317be18a1b11df02f063243d6fc4729d2fcfa90a6773861f0f31e16b17a69` |
| `parameter-files.sha256` | `3a7455492b2f7f842f5d61d2c7adb82023fefdbb292f9b726bbe343141b07717` |
| `selection-manifest.txt` | `0b90f205a5f6f1c97eb8d5ffc04f2c0b70d3f6c7b44b0885327931b50183f83a` |
| `selection-parity.txt` | `928e8503fcbf1bb069dd65c74911fed99368d586d84a04e43d1b531f269ea26a` |
| `selection-report.txt` | `b1026901d0e65d8f316ae8c1c706dbf711f6417ba3b1fd04a011a4d7aa7d94c5` |
| `validation-corpus.txt` | `5f40d3ea697a74ef0e1ff33615f0a939167dce39b05f0d5b40dc815cd2b06582` |
| `validator-report.txt` | `67bdeeb8c5bd82531abcf993640743778b2f64361c4597f4637f1d3cf1dd50d9` |

The parameter files themselves (`tuned_params.txt`, `final_iterate_params.txt`) are not committed. Their hashes are in `parameter-files.sha256` and equal those of the #458 and #460 runs.
