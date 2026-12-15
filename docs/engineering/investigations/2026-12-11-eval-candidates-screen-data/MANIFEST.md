# Equilibrium evaluation candidates: Phase 24 standalone qualification records (2026-12-11 and 2026-12-12)

Records of the native qualification of #475, #472 and #470, each alone against the frozen Phase 24 baseline (develop `51a56af`, jar SHA-256 `316641aba76718fcfb9bac761aa9b295ec248691f0408f1ab2659a2b8be86c29`). Preregistrations and results are on each PR, and decisions are in `dev-entries/phase-24.md`. `SHA256SUMS` lists every file here.

| PR | Tested commit (tag) | Jar SHA-256 | Seed | PGN SHA-256 (decompressed) |
|---|---|---|---|---|
| #475 | `7c1570d` (`archive/475-tested-on-51a56af`) | `5f2cd96f211cb898db2cb2bfc31ef0c2d920ad0e34349ca892adcd739f2b0133` | 20261227 | `9cdf12931f7dec078cde13f14bc14b93ab5b5dd3234d4a003cebd0456de77193` |
| #472 | `a5cbf85` (`archive/472-tested-on-51a56af`) | `5dafef29140fd8563cad23e888482c13da3f288312a4c06a35af8bf3fbe0047e` | 20261228 | `f9a0e72f181538d2341ef0347e50e1ccb89381d3ff41dbd743138fe85044422a` |
| #470 | `fd7cd04` (`archive/470-tested-on-51a56af`) | `d3119ca034f59161cd78aa9dbf63232404ee842e0957ba3276cda2080306d2dc` | 20261229 | `453d3c377f8628f52156aab8a8a7ce0d7c3ab5e1230e559a534262de1f45f20c` |

Per candidate folder:
- `run.json` is the screen configuration, and `provenance.json` is the launcher's record after the run.
- `screen-preflight.json` is the host preflight of the screen.
- `match.pgn.gz` holds the 2,000 games, compressed with `gzip -9 -n`.
- `bench-candidate-d13.txt` is the depth-13 bench. `bench-baseline-51a56af-d13.txt` at the top level is the baseline's.
- `ttd/` holds the paired time-to-depth variants, the raw runs, the preflight and the `bench_gate.py` verdict.

Common settings: 5+0.05, Threads 1, Hash 16, `EvalType=Classical`, identical option lists, concurrency 6, `8moves_v3.epd` (`1f055af4...41e5`) in random order with paired openings, one-sided resign `movecount=5 score=400`, Cute Chess 1.5.1.

Not included:
- The Cute Chess `arguments.json` of each screen, because it holds absolute paths. Their SHA-256 values: #475 `a15137b51d2e48123fffdbfdb72ca21e31c615739485dc1374516e17e8f27f2d`, #472 `422854e1df588f06826569da618108b8f523204e952aa9d1409e669f6d8cdc23`, #470 `add4edb4272f03df6e71b21329bdb6619eaf95e8c3a644f54b45c7108bf8ad2f`.
- The match logs and the pressure monitor series. These and the jars stay in the run folders on the bench host.
