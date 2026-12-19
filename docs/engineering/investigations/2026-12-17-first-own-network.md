# Empyrean I: can Vex train its own good network? (2026-12-17)

**Result: success. The first network trained with a corrected recipe beats Classical by 312 Elo (95 percent interval 270 to 362) over 400 games, and it passed both offline gates first.** The success rule, fixed in advance, was an interval wholly above zero.

The network is named **Empyrean I**. During the experiment it was called `vex-own-1`, and the plan, manifests, logs and checkpoints keep that name. `empyrean-1.nnue` is the same file, byte for byte (`docs/architecture/research/nnue/empyrean-1.md`).

One network was trained, once, on public Lichess evaluations. It has the shape Vex already runs and was played in the unchanged v0.8.1 jar. The default evaluator is still Classical, no production code changed, and the network is neither committed nor distributed. The plan, with the frozen rules and the pilot and data evidence, is `docs/superpowers/plans/2026-12-17-first-own-network.md`. The earlier match with a borrowed network is a separate experiment (`2026-12-17-playing-strength-direction.md`).

## Gates

| Gate | Rule | Result |
|---|---|---|
| Trainer | Contract tests pass, full schedule under 12 hours | Passed |
| Data | At least 100 million positions, labels follow the side to move | 253,793,559 positions, passed |
| Independent review | Findings resolved before the run | One blocking, five important and two minor findings. All fixed except one minor one, which was kept on purpose (ties between equally deep labels) |
| Training | One run, finite and falling loss, export matches the weights | Passed in under 8 minutes |
| Offline, without a search | Error below Classical, interval below zero | 19,050 against 32,279, difference -13,229 (-13,884 to -12,554), passed |
| Offline, after 10,000 nodes | The same | 10,501 against 18,495, difference -7,994 (-8,449 to -7,513), passed |
| Match | 95 percent interval above 0 Elo | +312 (+270 to +362), passed |

Errors are in millionths on 41,045 positions with Stockfish 19 labels, which were kept out of training. Intervals resample the 7,255 games behind those positions.

## Recipe

| Item | Value |
|---|---|
| Network | (768 to 256) x 2 to 1, clipped ReLU, QA 255, QB 64, output scale 444 |
| Trainer | bullet at `d8a6bee2654fa47c2ac826a5562d72287d703016`, CUDA 13.0 libraries, RTX 4060, driver 621.47 |
| Data | Lichess evaluations from Hugging Face, CC0 1.0, revision `8c5285259fdbf3218bf2582de9775dd1378f520b`, uploaded 2026-10-07 |
| Label | Deepest evaluation, first variation, mover-relative |
| Filter | No mates, checks, scores beyond 10,000, invalid positions, or best moves that capture or promote. No duplicate, and no relative of a labelled test position |
| Target | sigmoid(score / 400), squared error, no game results |
| Schedule | 40 superbatches of 6,104 batches of 16,384, which is 4,000,317,440 presentations or 15.8 passes |
| Optimiser | AdamW, learning rate 0.001, divided by 10 after superbatches 18 and 36 |
| Seed | 20261217 |
| Candidate | The last checkpoint, as fixed in advance |

The run is not bit-repeatable. GPU runs with the same seed and file give slightly different weights, so a second run would give a different network of unknown strength. The identity of this one is its checksum:

| File | SHA-256 |
|---|---|
| `empyrean-1.nnue`, played as `vex-own-1.nnue` | `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748` |
| `quantised.bin` from the trainer | `59959a89436ead603e8bc89796f2306e491c488af2c88295a606447ed5b0cf54` |
| `raw.bin`, the float weights | `a99560360f6d9f3305dfffd7f65951f94fb949fc4fb982347dffc32bff7dee27` |
| Training file | `05458d8a1db8725358e76bea82c110f6fbe6075f3d747ca1e67fb43bab8fbba3` |
| Holdout file | `10574bb8f10386ebd55767e0002a2b83620396adf864ffc5dd793481fc6b058a` |

## Training and validation

Other GPU work on the final training file: a 4-second probe of 1,500 batches just before the run measured speed (7.6 million positions a second) and memory (730 MB). Its weights were deleted and nothing else came from it. All other trainer runs used the 21.4 million-position pilot sample, including the test that `run.py` stops a run at its time limit.

bullet at this commit cannot compute a validation loss, so every checkpoint was scored on the 1,000,000 holdout positions after the match, for this table only.

| After superbatch | 1 | 2 | 10 | 18 | 19 | 30 | 37 | 40 |
|---|---|---|---|---|---|---|---|---|
| Holdout loss | 0.008314 | 0.007942 | 0.007483 | 0.007413 | 0.007268 | 0.007235 | 0.007216 | 0.007215 |

A constant prediction scores 0.025189. The mean training loss of the last superbatch was 0.007173, so the gap between training and holdout data from the same source is small. The holdout says nothing about positions from other sources, such as Vex's own games. Checkpoint 40 has the lowest holdout loss, by a margin far below any meaningful size (0.0072147 against 0.0072150 and 0.0072153 for checkpoints 39 and 38). The curve is nearly flat after the first drop of the learning rate, so more of the same schedule would probably gain little. Width, data and the learning rate were not varied, and nothing here says which of them limits the network.

Before any score of the candidate on the yardstick, the final weights matched an independent integer calculation on 2,000 of 2,000 positions and on their 2,000 colour-flipped twins, at output scale 400 and again at 444. Incremental updates showed no difference from full rebuilds in 100 searches (4,545,591 nodes, one evaluation in 256 checked). Integer weights cost 5.8 centipawns on average against the float network.

## Match

| | |
|---|---|
| Games | 400 of 400, 200 complete colour-reversed pairs, seed 20261218, not used before. One of the 200 openings also occurred in the feasibility match. Without that pair the result is +311 (269 to 361) |
| Network wins, draws, losses | 326, 34, 40 |
| Score | 85.8 percent (82.6 to 88.9) |
| Elo | **+312 (+270 to +362)**. Resampling the pairs gives 269 to 359 |
| Points per pair (2, 1.5, 1, 0.5, 0) | 134, 27, 33, 3, 3 pairs |
| As White, as Black | 85.3 and 86.3 percent |
| Endings | 366 mates, 13 repetitions, 13 by the fifty-move rule, 8 with insufficient material |
| Time losses, illegal moves, disconnects, crashes | none |
| Mean depth | 11.0 plies for the network and 11.15 for Classical (`match/move-stats.txt`). `result.json` shows 11.06 and 11.07, because its script can give a move's figures to the wrong side after a move without a comment |
| Evaluator check | Passed. The network side matched the network in 192 of 200 first searches and Classical in 3. The Classical side matched Classical in 197 and the network in 7 |
| Native speed | 410,000 nodes per second against 456,000 for Classical (medians of 3), a ratio of 0.90 |
| Host | 11.3 percent mean CPU and 14,593 MiB free before the start, at least 10,810 MiB free during the match. No other Java application |

Conditions were those of the feasibility match: native Windows, 5+0.05, one thread, six games at once, no adjudication.

## What this does and does not show

- The v0.8.1 engine can use a much stronger evaluator, and this recipe produced one. Why the earlier 17 networks failed is not isolated: trainer, amount of data, filtering and schedule all changed at once.
- A gap between two versions of one engine is usually larger than the gain against other engines. Strength against other engines was not measured.
- Only 5+0.05 with one thread was tested. Longer time controls and several threads were not.
- The output scale was fitted on Lichess positions, as registered. On the labelled positions, which come from Vex's own games, the fitted K is 0.98 for the network and 1.30 for Classical, so the network's centipawns run about 1.3 times larger there, and the search's pruning margins are in centipawns. Whether another scale plays better was not tested and nothing was retuned.
- The network scored +312 and Leorik's network +446, although this network has the lower error on the labelled positions (19,050 against 20,123, and 10,501 against 10,994 after a search). The two matches do not compare the networks. Leorik's ran at a scale that matches Classical on Vex positions (K 1.32 and 1.30), which the offline error ignores because it refits K. The openings also differed, and a desktop application ran beside the first match only. Which network is stronger, and why, is open.
- One run was made with one seed. The spread between runs is unknown. Nothing shows that the recipe or the shape is the best available.
- The match used the v0.8.1 jar. Current develop differs from it, and Empyrean I has not been qualified there.

## A fault found on the way

The published v0.8.1 jar prints the scores of search iterations that the search then discards. An offline comparison that reads the last printed score can pick up such a score. 6,806 of 41,045 rows changed, and Classical read this way passed the gate against itself (-99, interval -179 to -22). The independent review found this before the candidate existed. The gate used a build from commit `052004a7` instead, which returns the search's own score on 1,002 of 1,002 positions checked, gives Classical's registered 32,279 and 18,495, and fails Classical against itself. The numbers in the feasibility report do not come from the affected jar: its Classical scores are equal to these on every row. Moves and games are not affected.

## Cost

| Item | Amount |
|---|---|
| GPU | Full run just under 8 minutes (471 s by the trainer's timer, 460 s by the launcher, which reads the WSL system clock), pilot and tests about 3 minutes |
| Speed | About 8 million positions a second, 92,600 were needed for the 12-hour limit |
| Download | 44.07 GB of evaluations, 957 MB of CUDA archives |
| Disk outside the repository | 42 GiB export, 7.6 GiB training files, about 4 GiB tools and builds, 140 MiB checkpoints |
| Match | 16 minutes on the Windows host |
| Cloud | none |

The schedule was not extended although the run took about 1 percent of the allowed time.

## Evidence

The repository holds, in `2026-12-17-first-own-network-data/`: the programs (`vexnet/`, `prepare-data.sh`, `run.py`, `qualify.sh`, `offline-gate.sh` and the scripts they call), `data/` (file checksums, audit, comparison with the server export), `run/` (environment, loss curve, holdout loss and checksum of every checkpoint), `candidate/` (scale, parity, gates) and `match/` (frozen record, settings, start and end times, PGN, log, result). In its `arguments.json` the local folders are replaced by `RUN` and `TOOLS`, so its hash differs from the frozen one. `candidate/offline-scores.zip` holds every score behind the two offline gates, so `gate.py` reproduces them without an engine.

Kept outside the repository and identified by hash: the 20 data files (`data/shards.sha256`), `train.bf` and `holdout.bf` (`data/SHA256SUMS`), the 40 checkpoints (`run/checkpoints.sha256`), the network (`docs/architecture/research/nnue/empyrean-1.md`), the published v0.8.1 jar of the match (`match/run.json`) and the scorer jar built from commit `052004a7`, SHA-256 `dfe52fab20b32d6cdef2068c7925a401ad6198b6cfaa9bf27483e3965d1bc5e9`. That jar's manifest does not name the commit. The weights, all 40 checkpoints and the data files are kept outside the repository.
