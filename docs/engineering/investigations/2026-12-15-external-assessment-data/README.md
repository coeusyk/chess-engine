# External assessment of Vex v0.8.1 (#414)

[Protocol](../../2026-12-15-external-assessment-plan.md) · [Phase 23 record](../../../../dev-entries/phase-23.md)

| Archive | SHA-256 |
|---|---|
| `stage1-chess22k-1.14.zip` | `4f8cc07db53e5f824e34f410cefff36a6c9331e89e07607d0d6157fdced2643c` |

Extract each archive into its own directory (`s1`, `s2`). From the repository root use the published jar and the tools at `ef683bf`. This runs legal PGN replay only.

```sh
python3 tools/external_assessment.py --vex engine-uci-0.8.1.jar --stage s1/match.pgn s1/match.log s1/provenance.json
```

Each archive preserves the raw PGN, log, provenance, light pass and aggregate monitor records. `result.json` includes that stage's selection. The registration omits the local directory and privacy note. In `arguments-portable.json`, replace `{TOOLS}` with `C:\Tools` in the decoded strings before checking `sprt_linux.arguments_sha256` against provenance. Private process samples stay local.

To check the random openings, verify the SHA-256 of `noob_3moves.epd` against provenance, then use `read_pgn` and `reconcile_openings` from `tools/release-sprt-analyze.py`. Require 50 distinct keys, zero unknown and exactly two games per key. The assessment checks colour reversal. The release analyzer's sequential prefix test does not apply to random order.
