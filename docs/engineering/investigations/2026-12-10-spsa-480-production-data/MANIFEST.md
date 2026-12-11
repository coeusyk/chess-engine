# Manifest of the production SPSA campaign (#480)

The campaign was preregistered in #480 (Phase 24, Horizon #401). It has two parts: the SPSA of four pruning and reduction constants, run on qualified WSL2, and the native Windows acceptance SPRT of its final vector.

- **SPSA:** run by `tools/spsa_tune.py run` from a worktree at develop `79edf3b`. Its files are at the top of this folder.
- **Acceptance SPRT:** run by `tools/sprt_linux.py` from tools at develop `c94bf6e`. Its files are under `sprt/`.

The SHA-256 of every file here is in `SHA256SUMS`. PGNs are gzip-compressed without a timestamp (`gzip -n`).

Left out, with reasons:
- The per-iteration `match.log` files, as in the recovery-loop data.
- The SPRT's `arguments.json`, because it holds absolute paths. Its hash is given below.
- The SPRT's launch script, because it names local tool locations.
- The 10,000-game SPRT PGN and log. They stay in the run folder on the bench host and are identified by hash below.

## Outcome

The acceptance SPRT reached its 10,000-game cap without crossing a bound. Under the preregistered rule ("H0 or the cap ends the candidate as a null result"), the candidate is not promoted. The 60+0.6 games, conditional on H1, were not played. Production parameters are unchanged.

## SPSA

| Item | Value |
|---|---|
| Config | `config.json`; canonical config hash `6cb8dd7d17c0bdcb35aaad29e0a7319850126eb5637a67997ec57df5a98ac453` (as recorded at `run_start`) |
| Jar | the frozen Phase 24 baseline, built from `79edf3b`, SHA-256 `eb693075e76c28b17ce9a5b28aba55e49d02948dfd33409d85781873660acce6` |
| Tuning book | `tools/noob_3moves.epd` |
| Seed | 20261210 |
| Settings | a 0.002, c 0.5, alpha 0.602, gamma 0.101, A = 0.1 x iterations, tail fraction 0.2, 5+0.05, Hash 16, concurrency 6 |
| Outcome | `run_end` with `complete: true`, launcher wrapper exit 0 |
| Iterations | 100 of 100, each 64 games on its first attempt |
| Games | 6,400 counted, 0 discarded, 0 unspent |
| Time forfeits, illegal moves | 0 and 0 in every iteration |
| Plus against minus | 1,897 wins, 1,978 losses, 2,525 draws (draw ratio 0.395) |
| Per-iteration plus/minus Elo difference | SD 33.6 (32.2 over the first 50 iterations, 35.3 over the last 50) |
| Run | 2026-12-10, 09:56:00Z to 14:29:44Z (4 h 33.7 min), 2.74 min per iteration on average, longest 3.00 min |
| Host (`monitor-loop/monitor-summary.json`, 507 samples) | CPU mean 45.8 percent, maximum 99.4 percent; free host RAM minimum 2,318 MiB at 11:45:39Z; VM available minimum 4,625.7 MiB; swap 0 kB, pswpin and pswpout deltas 0 |
| Preflight | CPU mean 2.7 percent, free host RAM minimum 8,354 MiB, passed |

The free host RAM minimum was below the start floor of a match, with no swap. Its cause is not established. Between about 12:05 and 12:35Z, single-core low-priority Maven test runs and a Windows checkout update ran on the host. The 11:45Z minimum came before them.

### Final vector

This is the mean of iterates 81 to 100, the preregistered rule. Recomputed from `spsa-log.jsonl`, it equals `final_values` in `run_end`.

| Parameter | Production | Range | Final theta | Mean value | Candidate | Change |
|---|---|---|---|---|---|---|
| `LMR_LOG_DIVISOR_X100` | 170 | 130 to 210 | +0.2636 | 180.55 | 181 | +6.5 percent |
| `RFP_MARGIN` | 80 | 60 to 100 | -0.0227 | 79.55 | 80 | 0 |
| `FUTILITY_MARGIN_DEPTH_1` | 150 | 110 to 190 | -0.2468 | 140.13 | 140 | -6.7 percent |
| `RAZOR_MARGIN_DEPTH_1` | 300 | 240 to 360 | -0.2105 | 287.37 | 287 | -4.3 percent |

### Trajectory (engine values after iteration k)

| k | LMR divisor | RFP | Futility | Razor |
|---|---|---|---|---|
| 1 | 170 | 80 | 150 | 300 |
| 10 | 172 | 80 | 150 | 299 |
| 20 | 171 | 79 | 147 | 293 |
| 30 | 174 | 79 | 147 | 295 |
| 40 | 176 | 78 | 146 | 295 |
| 50 | 178 | 78 | 145 | 292 |
| 60 | 178 | 78 | 143 | 291 |
| 70 | 180 | 78 | 142 | 290 |
| 80 | 181 | 79 | 141 | 289 |
| 90 | 180 | 80 | 140 | 287 |
| 100 | 181 | 80 | 140 | 287 |

**Perturbations.** The half-widths were 20, 10, 20 and 30 values at iteration 1 (c_k 0.500), and 12.6, 6.3, 12.6 and 18.8 at iteration 100 (c_k 0.314). Over the run, a_k fell from 0.00047 to 0.00012.

**Saturation:** none. No iterate reached a range edge (the extremes were theta +0.274 and -0.269), and no perturbation was clipped.

**Window 81 to 100** (theta slope per iteration):
- LMR divisor: +0.0004
- futility: -0.0001
- razor: -0.0035
- RFP: +0.0014; it went down to -0.134 and then came back toward 0.

These are tuning records. They show no strength difference.

## Acceptance SPRT (native Windows)

| Item | Value |
|---|---|
| Candidate | `sprt/candidate-params.txt` (SHA-256 `4d7e9bb9c8a105d3ea76dcd19a21165de2cc3c4af9e661bceb97edfb90c8a13d`) applied with `--param-overrides` on the baseline jar |
| Reference | the same jar with no override file, production defaults |
| Settings | SPRT [0, 5], alpha = beta = 0.05, cap 10,000; 5+0.05; Threads 1, Hash 16, Classical, identical option lists; concurrency 6; `8moves_v3.epd` (SHA-256 `1f055af431656f09ee6a09d2448e0b876125f78bb7b404fca2031c403a1541e5`), random order, seed 20261224, paired openings; one-sided resign (`movecount=5 score=400`) |
| Launcher | `tools/sprt_linux.py` from develop `c94bf6e` (SHA-256 `7eb7c42c1baf570ba7f6129d568754f0f0360500d041df65338bf2bdd5f6547e`), wrapper `sprt/candidate_sprt.py` |
| Argument array | SHA-256 `f9f9abc604b9f616a72290f1bf2b12f0126af1181a5b0cfb6e0e33d497642c94`; `arguments.json` (not kept) SHA-256 `05731f55fb869dc1876e56ed74e052f1f36ce4954fab4cc4349a4eb765d902c6` |
| Prepare-only checks | engine echo equal to the four candidate values; no override argument and no echo on the reference side; identical option lists (`sprt/provenance-prepared.json`) |
| Attempt 1 | not started: the preflight measured free host RAM minimum 8,145 MiB against the 8,192 MiB floor (`sprt/attempt-1-preflight-failed/preflight.json`) |
| Attempt 2 | preflight passed (8,286 MiB, CPU 3.2 percent); first game 14:39:15Z, wrapper exit 0 at 21:02:31Z |
| Result | 10,000 games, 2,983 wins, 2,895 losses, 4,122 draws for the candidate (50.4 percent); Cute Chess LLR 0.393 against bounds of -2.94 and 2.94; Elo +3.1 +/- 5.2 |
| Pairs (descriptive) | 5,000 complete pairs, mean pair score 0.5044, SE 0.0038 (sample variance), Elo +3.1 (95 percent -2.1 to +8.2) |
| Validation | `COMPLETE_CAP`: 10,000 games, 5,000 complete pairs, 0 abandoned, 0 unterminated; no time forfeit, no illegal move |
| Host (`sprt/monitor/monitor-summary.json`, 708 samples) | CPU mean 49.2 percent, maximum 85.2 percent; free host RAM minimum 2,590 MiB; VM available minimum 12,100.5 MiB; swap 0 |
| Bench-host files | `match.pgn` SHA-256 `08ddeeb2cac3c7f46dc43ced30108314f9c02ddf674063749166380fceb9d592`, `match.log` SHA-256 `1fef635edd1baac55e4d9c6a10f69c4de78512576181ea8e3079f8948fd45c61`, `provenance.json` (kept here) SHA-256 `8842a17aa420636df44aabb6696bf0c016bbb388da54d326c75eeb55032c6c6e` |

What the SPRT shows: no gain of the size the test was built for was established. The estimate is compatible with no difference and with a small gain or loss of a few Elo. It is not evidence that the vector is weaker.
