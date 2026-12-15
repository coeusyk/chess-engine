# Resumable SPRT execution: feasibility assessment (2026-12-15)

Status: assessment only, nothing implemented. The requirement was accepted by the owner on 2026-12-15 and implementation is deferred. Section 2 and the Fastchess comparison were refined the same day. Trigger: the #475 acceptance SPRT of 2026-12-12 was stopped for a host shutdown after 964 games (35 min). It could not be continued and was replaced by a fresh SPRT with a new seed. This note asks whether an interrupted SPRT can be continued without changing its statistical guarantees, using Cute Chess 1.5.1 and the existing Vex tools, or an established tool instead.

## 1. What the current tools do (demonstrated)

| Fact | Evidence |
|---|---|
| Cute Chess 1.5.1 has no resume. A relaunch starts the SPRT from zero | `cutechess-cli --help` lists no resume option; the 2026-12-12 stop |
| Cute Chess 1.5.1 accepts `-openings ... order=sequential start=N` | `cutechess-cli --help` |
| A graceful stop leaves a valid, classified archive | the 2026-12-12 run: `INTERRUPTED`, `archive_valid: true`, 0 finished games unrecorded, 0 in flight discarded, 6 unterminated games recorded as `*` |
| The Cute Chess SPRT is a game-level model: win, draw and loss counts with Jeffreys +0.5, BayesElo with an estimated draw Elo. Its LLR is a function of the cumulative counts only | `tools/release-sprt-analyze.py` port of `sprt.cpp`. It gives 2.946 and 2.958 for the two boundary runs of 2026-12-13 and 2026-12-14, where Cute Chess printed 2.95 and 2.96. For the interrupted run it gives 0.397 against the last printed 0.375, because Cute Chess prints every 10 games and the last games came after that line |
| The SPSA loop already resumes safely: its append-only log is the only state, and an iteration that started but never ended is discarded and replayed with the same seeds | `tools/spsa_tune.py`, used for the 6,400-game #480 campaign |

The LLR can therefore be rebuilt exactly across segments by summing the counts of completed segments. No new statistical model is needed to continue the test Vex already runs.

## 2. Statistical questions

- **Opening schedule and independent observations.** `order=random` with `-srand` replays the same draws from the start, so a relaunch with the same seed repeats openings already played. A fixed schedule avoids this: the book is shuffled once with the run seed into a schedule file whose hash is recorded, and segment k is played with `order=sequential start=k*S+1`, `-games 2S` and `-repeat`. Each opening pair is then played once, in a known order.
- **Equivalence with the intended model.** The statistic is `cutechess_llr(W, L, D, elo0, elo1)` on the summed counts of committed segments. That is the same function Cute Chess evaluates on its own running counts: Jeffreys +0.5 per class, draw Elo re-estimated from the cumulative counts, logistic elo0 and elo1 converted to BayesElo. The value at a given set of counts is therefore identical, not an approximation. The port reproduces the printed LLR within its two printed decimals. There are three differences, and all concern when the function is evaluated, not what it is:
  - Cute Chess evaluates after every finished game, and the supervisor evaluates after each committed segment.
  - At a Cute Chess boundary, the counts can include a game whose pair partner is still in flight. A segment boundary holds whole pairs only.
  - A Cute Chess stop at a boundary can leave games unscored, while a segmented run has none.

  A pair-based LLR (the pentanomial model of Fishtest and Fastchess) would be a different test with different Elo units. Adopting one would need a new preregistration and is not required for resumption.
- **Error rates and stopping time.** Checking the LLR only at segment ends is group-sequential monitoring. A simulation was run with the empirical pair distribution of the #475 restart (1,588 pairs), tilted to true Elo exactly 0 and exactly +5 (the hypotheses, where errors are most likely). It used the Cute Chess LLR, bounds ±2.944, cap 10,000 games and 2,000 trials per cell. Intervals are Wilson 95 percent.

  | True Elo | LLR checked | Wrong decision | Correct decision | Cap reached | Games to a decision, p10 / p50 / p90 |
  |---|---|---|---|---|---|
  | 0 | every pair | false H1 0.0175 (0.0126 to 0.0242) | 0.345 | 0.637 | 3,746 / 6,890 / 9,302 |
  | 0 | every 32 pairs | false H1 0.0195 (0.0143 to 0.0265) | 0.318 | 0.662 | 3,968 / 6,976 / 9,344 |
  | +5 | every pair | false H0 0.0170 (0.0122 to 0.0237) | 0.337 | 0.646 | 3,854 / 6,780 / 9,288 |
  | +5 | every 32 pairs | false H0 0.0175 (0.0126 to 0.0242) | 0.334 | 0.648 | 3,968 / 6,912 / 9,280 |

  Checking every 32 pairs cannot be told apart from checking every pair at this trial count. Both false-decision rates stay well below the nominal 0.05. The cap, not the monitoring interval, dominates the stopping behaviour: at either hypothesis, about two runs in three end at the cap. Segmenting delays a decision by less than one segment (64 games) on average. A first exploratory pass with 400 trials per cell gave the same picture (false H1 0.025 and 0.015, false H0 0.015 and 0.007), within its wider sampling error.

  Two limits. The simulation draws pairs independently from one empirical distribution, so it does not model drift in host conditions. It also checks only the two hypothesis points. The game-level model ignores the pairing: on the same data, twice the variance of a pair mean is 0.968 of the per-game variance, so treating games as independent slightly overstates the variance and is conservative.
- **Selection bias from discarding and replaying.** Counting the finished games of an interrupted segment would bias the result, because games that finish first are shorter (quick wins and losses). The magnitude has not been measured, so this is a theoretical concern. The design avoids it rather than correcting it: a segment counts only when it is complete (`COMPLETE_CAP` for its 2S games), and an interrupted segment is discarded whole and replayed with the same openings. Discarding is unbiased under these conditions:
  - **The interruption does not depend on the results.** A host shutdown, a stop file or a power loss qualifies. The ledger logs the reason for each discard, and an operator must not stop a segment because of its interim score. With the stop file this is enforced by procedure, as it is today.
  - **A replay is not a choice among outcomes.** The replayed segment's results are taken whatever they are. A discarded segment cannot be replayed twice to pick between results, because the ledger allows one replay per discard event and records it.
  - **Engine-side failures stop the run instead of being replayed.** A segment that fails validation for an engine-side reason (a crash, a time loss, an illegal move) stops the run for review. Replaying it would hide a defect that is correlated with particular openings.

  Replaying the same openings, rather than drawing new ones, keeps every opening pair in the committed data exactly once.

  **Correction (2026-12-15, later the same day).** "Discarding is unbiased under these conditions" is too strong. An interruption at a time that does not depend on the results still tends to hit a long segment, because a long segment occupies more of the clock. If the score of a segment is correlated with its duration, discarding the segment in flight and replaying it shifts the expected committed total by -Cov(score, duration) / E[duration] per interruption. Finishing the segment before pausing has no such effect. `2026-12-15-resumable-sprt-data/length_bias.py` checks both statements on a toy and sizes the shift from the #475 restart: about -0.004 score points, -0.03 draws and -0.0002 LLR per interruption, against bounds of +/-2.94. That is negligible there, but it is an estimate from one archive under independent pairs, and not a proof for other engines, controls or hosts. The conditions above are still needed. They remove the larger bias of an operator or a defect choosing which results count. The implementation plan (`docs/superpowers/plans/2026-12-15-segmented-sprt-supervisor.md`) therefore makes the pause at a segment boundary the normal way to stop, and where it differs from section 4 the plan applies.
- **Exactly-once accounting.** One fsynced JSON line per committed segment in an append-only ledger, written only after validation, gives exactly-once counting at segment granularity across crashes and power loss. A crash before the line is written replays the segment. A crash after it skips the segment.
- **Identities.** The ledger header records the SHA-256 of both jars, the book, the schedule file, the argument template, the tools and the settings. A resume refuses to continue if any of them differs, the same fail-closed rule as `sprt_linux.py`'s manifest check.
- **The restart practice used so far** (abandon, then a fresh SPRT with a new seed) is valid, because the shutdown did not depend on the results. It only wastes the games already played.

## 3. Established tools

- **Fastchess** documents `-config file=config.json` with `stats=true` (resume with statistics), an autosave every 20 games, `start=` and `-srand`, and pair-based SPRT models (`normalized`, `logistic`, `bayesian`). Its source, as summarised by the DeepWiki index of the repository:
  - `saveJson()` serialises engines, configuration and statistics, on autosave and on interruption.
  - A resumed run rotates the shuffled book by `start - 1 + completed_matches / games`.

  That offset is a count, not a record of which openings finished. With concurrent games finishing out of order, a resume can repeat or skip the openings that were in flight. This comes from reading the source description and has not been reproduced. None of it is demonstrated on this host, where Fastchess is not installed.

  Cost of adopting it:
  - an install and a qualification run against Cute Chess results;
  - adapting `match_validation.py`, the PGN pipeline and the provenance records to its log and PGN format;
  - an adjudication parity check;
  - a new preregistration of the SPRT model (its pair-based models are different tests), or a check that its `bayesian` model reproduces the Cute Chess LLR.

  That is about 1.5 to 2.5 days, and it still leaves the in-flight opening question to verify. The custom supervisor (section 4) is about 1 to 1.5 days and keeps the qualified pipeline and model unchanged. Fastchess becomes the cheaper path only if the project moves to a pair-based SPRT for other reasons. Then its resume, its pentanomial statistics and its throughput would come together, and the supervisor would not be needed.
- **OpenBench and Fishtest** are resumable by design: workers submit batches of pairs to a server that holds the pentanomial counts. They bring a server, a database and workers, which is more infrastructure than one host needs.

## 4. Recommendation

The guarantees are achievable with Cute Chess 1.5.1 and the current tools by a thin segment supervisor. Its pattern already exists in `spsa_tune.py`, and Cute Chess, `sprt_linux.py`'s argument builder, `match_validation.py` and the LLR port are reused unchanged. Fastchess is the alternative if a move to a pair-based SPRT is wanted later for other reasons. Resumption alone does not justify that move.

**Scope.** One script, `tools/segmented_sprt.py`, with `prepare` (schedule file, manifest, ledger header), `run` and `resume`. Segment size 32 pairs (64 games, about 2.5 min at concurrency 6). Each segment launches `cutechess-cli` with `-games 64 -repeat` and the schedule offset, validates the segment, appends the ledger line, computes the cumulative LLR and stops at a bound or the cap. The existing stop file and hard stop are kept.

**Acceptance criteria.**
1. Unit tests: ledger replay, discard of an incomplete segment, refusal on any hash change, schedule offsets that never repeat a pair, and LLR equality with `cutechess_llr` on the counts of archived runs.
2. A recorded interruption drill on a short real run (stop mid-segment, resume). The ledger holds each segment once, and no opening pair repeats.
3. Agreement on one archived SPRT: replaying its counts in segments reaches the same boundary decision, within one segment of the original stopping point.
4. Discards are logged with their reason, a discarded segment is replayed at most once per discard event, and a segment that fails validation for an engine-side reason stops the run instead of being replayed (section 2, selection bias).
5. No change to bounds, model, settings or validation rules. Interrupted runs stay classified as they are today until a run completes through the supervisor.

**Effort.** About 1 to 1.5 days: the script and tests in a day, then the drill and the archived-run check (about 1 h of host time). Not authorized tonight.

**Value.** One interrupted SPRT so far cost 964 games (35 min) and a restart. Resumption matters most for long SPRTs near the cap (6 to 7 h), which are exactly the ones most likely to overlap a shutdown.
