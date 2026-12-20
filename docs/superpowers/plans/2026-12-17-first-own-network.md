# Can Vex train its own good network? One attempt (2026-12-17)

**Goal:** train exactly one network of Vex's existing shape and learn whether this project can make a network that beats Classical.

Status: **complete, success.** The network, now named Empyrean I and called `vex-own-1` in this plan's records, beats Classical by 312 Elo (270 to 362) over 400 games. Results: `docs/engineering/investigations/2026-12-17-first-own-network.md`. The text below is the plan as executed.

Approved by the owner on 2026-12-17 with amendments, which are included below, and the change of data source on the same day. Synapse is the primary playing-strength direction, and discretionary work on classical terms and search heuristics waits for this result. The approval covers the installation, the download, the pilot, one training run of at most 12 GPU hours and one 400-game match if the offline gate passes. It covers no change of production code or default, no shipping, no push, no merge, no further experiment and no cloud compute.

**Why now.** A borrowed network beat Classical by 446 Elo (394 to 517) in the unchanged engine, so the evaluator and the search are ready (`docs/engineering/investigations/2026-12-17-playing-strength-direction.md`). All 17 networks trained here were worse than Classical offline and the best was no better than counting material. They saw at most 1 million positions. The first networks of this shape in Calvin and Leorik saw 250 and 622 million.

## The recipe

| Item | Value | Why |
|---|---|---|
| Shape | (768 to 256) x 2 to 1, clipped ReLU, scale 400, QA 255, QB 64 | What Vex already runs |
| Trainer | [bullet](https://github.com/jw1912/bullet) at `d8a6bee2654fa47c2ac826a5562d72287d703016`, dependencies pinned by `Cargo.lock`, CUDA 13.0 runtime libraries from NVIDIA's archives | Used by Calvin and Leorik for this shape |
| Schedule | 40 superbatches of 6,104 batches of 16,384, which is 4.0 billion presentations | bullet's example |
| Optimiser | AdamW with bullet's defaults: decay 0.01, betas 0.9 and 0.999, weights clipped to 1.98 | The clip keeps every sum of 32 feature weights and a bias inside 16 bits |
| Learning rate | 0.001, divided by 10 after superbatches 18 and 36 | Kept from the example. Both drops fall inside the run, and nothing measured here argues for other values. It is a starting point and not a proven optimum |
| Target | sigmoid(score / 400), mover-relative, squared error on sigmoid(output) | The unit of Vex's output scale |
| Game results | off (`ConstantWDL 0.0`) | The export has none. The example uses 0.75 |
| Seed | 20261217, one run | The GPU run is not bit-repeatable, see the pilot |
| Candidate | the last checkpoint | No selection |

Changed from the example: width 256 for 128, clipped ReLU for squared clipped ReLU (Vex's activation), no game results, own data, and a checkpoint after every superbatch for the loss curve. The Leorik network is not used for labels, starting weights, filtering or selection.

## Data rules, frozen before the candidate exists

Source: the [Lichess evaluations](https://huggingface.co/datasets/Lichess/chess-position-evaluations) that Lichess publishes on Hugging Face, CC0 1.0, at revision `8c5285259fdbf3218bf2582de9775dd1378f520b` (data uploaded 2026-10-07, 416,442,401 positions with one row per variation, 20 parquet files, 44.07 GB). Every file is checked against the SHA-256 in that revision (`fetch.py`).

The owner approved this copy on 2026-12-17 in place of the server export of 2026-12-02 (22,553,228,074 bytes), whose server sent about 95 KB a second. The first 2,471,058 positions of the server export were all found in the copy, and 2,463,498 of them (99.7 percent) have the same score, best move and depth. Of the other 7,560, 6,448 differ in depth, as expected when a position was analysed again between the two dates (`mirror_check.py`, `data/mirror-comparison.txt`). The partial server file was deleted.

1. One label per position: the evaluation with the highest depth, then the most nodes, and its first variation. The choice is made over the whole export before any filter. Rows of one position that cross a file boundary are joined, and the program counts positions with a second run of rows, which must be zero.
2. Drop mates, scores beyond 10,000 centipawns, invalid positions (material that no game can reach included), positions in check, positions whose best move is missing or illegal, and positions whose best move is a capture (en passant included) or a promotion.
3. Drop every position of the 41,045-position yardstick, its colour-flipped twin and its file mirrors. Castling and en passant rights are ignored, so the exclusion is wider than needed.
4. Remove duplicate network inputs and keep the deepest label.
5. Split by a key that is equal for a position, its colour flip and its mirrors, so no relative of a training position is in the holdout. The holdout has 1,000,000 positions.
6. Shuffle with a fixed seed. The file order does not depend on the order of the export.

No minimum depth is set: 0.3 percent of the pilot labels are below depth 15 and the median is between 20 and 25.

## Gates

- [x] **1. Trainer qualified** (evidence below). Stops: full schedule over 12 hours, setup over one working day.
- [x] **2. Data.** Whole export, rules above, audit of depth, score, material, phase, duplicates and orientation. Stop if fewer than 100 million training positions remain, or if either colour's labels do not follow material in the mover's favour.
- [x] **3. Independent review** of the data, target and export contracts (result below).
- [x] **4. One training run** (accepted after 244,160 of 244,160 batches, under 8 minutes. A 4-second probe of 1,500 batches on the same file measured speed and memory just before, and its weights were deleted) through `run.py`: killed at 12 hours, on a loss that is not finite, or when a superbatch's mean loss is over twice the lowest so far. The last checkpoint counts only if the last batch of every superbatch was logged (the trainer logs every 32nd batch and the last), the data file is unchanged and the export matches the weights. No second run.
- [x] **5. Scale** (444, frozen with the network's hash at 21:02:35 UTC, before any score of the candidate on the yardstick. Classical had been scored on it before, for the baseline). `calibrate.py` fits the integer output scale once on 200,000 holdout positions, with K fixed to Classical's. It is frozen with the network's hash before the yardstick is touched.
- [x] **6. Offline gate** (passed: 19,050 and 10,501). On the 41,045 positions the error must be below Classical, without a search (32,279) and after 10,000 nodes (18,495), each with its 95 percent interval of the paired difference wholly below zero (`gate.py`, resampling the 7,255 source games and refitting K). Both evaluators are scored with one jar built from commit `052004a7`, which is v0.8.1 except for the display of discarded iterations. Stop if either fails. Nothing is retuned afterwards.
- [x] **7. One match** (326 wins, 34 draws, 40 losses, no faults). 400 games against Classical with the configuration, launcher, evaluator check, host check and void rule of the feasibility match, and seed 20261218.

## What the result means

- **Success:** the 95 percent interval of the match lies wholly above zero. Vex can make its own network. Whether it replaces Classical is a separate decision that needs the normal project gates.
- **Failure:** a stop at gates 1 to 6, or an interval wholly below zero.
- **Inconclusive:** anything else.

Failure and inconclusive both end the work with the evidence kept. There is no extension, repeat, second data set or self-play generation without a new approval.

## Pilot evidence (2026-12-17)

Sample: shards 0 and 10 of the 20 that Lichess publishes as parquet, 36.4 million positions, 21.4 million left for training. One superbatch.

| Check | Result |
|---|---|
| Throughput | 3.8 million positions a second with loading, with a desktop application open. The requirement is 92,600. The schedule needs about 18 minutes |
| Learning | Holdout loss 0.0083 against 0.0256 for a constant |
| Independent loss | 0.0079 from own code on the rows of the last 32 batches, bullet logged about 0.0082 while still learning them |
| Game results have no influence | Two runs with all results set to draw or to win differ by 0.0023 (root mean square), the same as two runs on one file (0.0022 to 0.0023). The formula multiplies the result by zero |
| Orientation | Material agrees with the label in 87 percent of clear cases for either colour. Unit tests compare a position and its colour-flipped twin, and bullet's own text conversion |
| Feature layout and export | Vex equals an independent integer calculation on 2,000 of 2,000 positions of both colours and on their colour-flipped twins, which score the same |
| Quantization | Integer against float: 6.0 centipawns on average, 39 at most, loss 0.00833 against 0.00831 |
| Incremental updates | No difference in at least 7,400 sampled rebuilds over 40 searches |
| Scale fit rehearsed | On 200,000 holdout positions the pilot network has error 20,398 and Classical 33,632 |

Three findings from the pilot:

- bullet at this commit prints that validation data is not implemented and ignores the holdout. `holdout.py` scores every checkpoint after the run. It cannot influence the run, because the last checkpoint is the candidate.
- The first version of the data program did not know the integer type of the depth column and read every depth as missing. The audit showed it. Unknown types now stop the program, and the sample was rebuilt.
- The pilot network was not scored on the yardstick, so that stays unseen until gate 6.

## Independent review (2026-12-17)

One read-only review by `gpt-6.2-sol` at medium effort, confirmed in its session record. It found score orientation, label choice, keys, the split, the target, the schedule, the export layout and the integer ranges correct, and recomputed the keys of all pilot records without an overlap. Its findings and what was done, all before any candidate exists:

| Finding | Outcome |
|---|---|
| Blocking: v0.8.1 prints scores of iterations that the search discarded, and the gate would have read them | Confirmed. The display changes 6,806 of 41,045 scores, and Classical scored through it passes the gate against itself (-99, interval -179 to -22). The gate now uses the build named above. It searches the same 4,360,731 bench nodes as v0.8.1 and equals the search's own return value on 1,002 of 1,002 positions (`ApiCheck.java`). Classical's 18,495 is unchanged, because it did not come from the affected jar |
| Impossible positions and illegal best moves could enter | Fixed with a material check and a legality check, with tests. In the sample the first removes 10,916 more positions and the second none |
| The interval ignored that positions share games | Fixed. The interval resamples games and refits K. `gate.py selftest` covers it |
| Missing or repeated score rows could change the comparison silently | Fixed. Each row needs exactly one score |
| Write and read errors could pass unnoticed, and bullet can report success without an export | Fixed outside bullet, which stays at its pinned commit: sizes and counts are checked when the data is written, and `run.py` checks the result. Its time limit was tested on a real run |
| The scale was a ratio of two fits | Replaced by a direct fit of the integer scale. For the first pilot network, on 200,000 holdout positions of its own sample, 444 instead of 445 |
| Equal depth and node counts are broken by the lower score | Kept. One such case was found in the pilot, 13 centipawns apart |

The data files are byte-identical with one thread and the input files in reverse order. The pilot sample was rebuilt with the final rules (21,384,661 training positions).

## Data result (2026-12-17)

| Check | Result |
|---|---|
| Download | 20 of 20 files match their SHA-256, 44,069,249,584 bytes |
| Completeness | 1,003,347,246 rows and 416,442,401 positions, exactly the published numbers. No position crosses a file boundary and none has a second run of rows, so the deepest label is chosen over all rows |
| Dropped | 81.8 million best move captures, 51.5 million mates, 25.1 million in check, 0.7 million promotions, 0.3 million scores beyond the limit, 0.2 million invalid, 1 illegal best move, 266 yardstick positions |
| Duplicates | 1,958,559 removed over all files, 70,369 of them more than 100 centipawns from the kept label |
| Result | 253,793,559 training positions (minimum 100 million) and 1,000,000 holdout positions. No shared position, colour flip or mirror among training, holdout and yardstick, and no repeated input |
| Depth | 5.7 percent below 20, 53.5 percent from 20 to 24, 40.8 percent at 25 or more |
| Phase | 2 to 11 men 13.6 percent, 12 to 19 men 23.7 percent, 20 to 27 men 37.1 percent, 28 to 32 men 25.6 percent |
| Material | Level in 51 percent, one pawn in 28 percent |
| Orientation | Where one side is at least 2 pawns up and the score is at least 100 centipawns, they agree in 88.3 percent with white to move and 88.6 percent with black to move |
| Independent check | `independent_check.py` shares no code with the data program. Of 161,727 positions looked up in the raw rows, 160,900 have the same label and none has the opposite sign. The other 827 can have a deeper colour-flipped twin |

The identities are in `data/`. Training reads `train.bf` with SHA-256 `05458d8a1db8725358e76bea82c110f6fbe6075f3d747ca1e67fb43bab8fbba3`.

## Baseline confirmation before the candidate (2026-12-17)

`offline-gate.sh` is the one pipeline for every evaluator: pinned scorer jar and labels, a new output folder, 12 workers, `score.py`, then `gate.py`. Run with Classical as its own candidate, it scored Classical twice. Both runs are identical row by row and give 32,279 without a search and 18,495 after 10,000 nodes, the registered values, so no baseline correction is needed. The comparison returns a difference of 0 with an interval of 0 to 0 and FAIL at both gates. The same scores read through the affected v0.8.1 display passed the gate, so this is the check that would have caught it.

## Cost

| Item | Amount |
|---|---|
| Installation | 957 MB of CUDA archives in user space, no administrator rights, no system change |
| Download | 44.07 GB, and about 60 GB of disk in use outside the repository |
| GPU | pilot and tests about 3 minutes, full run under 8 minutes |

## Outstanding

Final independent review of the finished work: done on 2026-12-18 by `gpt-6.2-sol` at medium effort (confirmed in its session record), read-only, from the primary evidence. It recomputed the data and checkpoint checksums, the separation of all 253,793,559 training positions from the holdout and the yardstick, the export against checkpoint 40, both gates and the match statistics, and found the registered success supported. Its findings, all on reporting, were applied: the throughput probe is disclosed, the freeze is stated as before any candidate score, the per-side depth figures were corrected (`move_stats.py`), the external inputs are listed with their hashes, the offline scores are included, the shared opening and the start times are stated, and the claims about the earlier networks were narrowed. Not verifiable from the files: that no unlogged run took place.

Nothing else under this approval. Making the network the default, distributing it, training another or playing another match each needs a new decision by the owner. The files of this work are not committed.
