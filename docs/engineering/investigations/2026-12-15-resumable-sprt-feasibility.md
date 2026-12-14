# Resumable SPRT execution: feasibility assessment (2026-12-15)

Status: assessment only, nothing implemented. Trigger: the #475 acceptance SPRT of 2026-12-12 was stopped for a host shutdown after 964 games (35 min). It could not be continued and was replaced by a fresh SPRT with a new seed. This note asks whether an interrupted SPRT can be continued without changing its statistical guarantees, using Cute Chess 1.5.1 and the existing Vex tools, or an established tool instead.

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
- **Cumulative LLR.** The LLR is the Cute Chess formula on the summed counts of committed segments (section 1). A pair-based LLR (the pentanomial model of Fishtest and Fastchess) would be a different test with different Elo units. Adopting one would need a new preregistration and is not required for resumption.
- **Sequential stopping.** Checking the LLR only at segment ends is group-sequential monitoring. A simulation with the empirical pair distribution of the #475 restart (1,588 pairs), tilted to true Elo 0 and +5, 400 trials per cell, cap 10,000 games, gave the results below. Checking every 32 pairs does not inflate the error rates. The cap truncates more runs than it does with continuous checking, which is already true of the current test.

  | True Elo | LLR checked | H1 | H0 | Cap | Mean pairs |
  |---|---|---|---|---|---|
  | 0 | every pair | 0.025 | 0.372 | 0.603 | 4,270 |
  | 0 | every 32 pairs | 0.015 | 0.340 | 0.645 | 4,440 |
  | +5 | every pair | 0.340 | 0.015 | 0.645 | 4,418 |
  | +5 | every 32 pairs | 0.355 | 0.007 | 0.637 | 4,418 |

  The game-level model ignores the pairing. On the same data, twice the variance of a pair mean is 0.968 of the per-game variance, so treating games as independent slightly overstates the variance and is conservative.
- **In-flight games and incomplete pairs.** When a run stops, the games that have already finished are biased towards short games (quick wins and losses). Counting them would bias the result. The magnitude has not been measured; this is a theoretical concern. The design avoids it rather than correcting it: a segment counts only when it is complete (`COMPLETE_CAP` for its 2S games), and an interrupted segment is discarded whole and replayed with the same openings. The discard does not depend on any result.
- **Exactly-once accounting.** One fsynced JSON line per committed segment in an append-only ledger, written only after validation, gives exactly-once counting at segment granularity across crashes and power loss. A crash before the line is written replays the segment. A crash after it skips the segment.
- **Identities.** The ledger header records the SHA-256 of both jars, the book, the schedule file, the argument template, the tools and the settings. A resume refuses to continue if any of them differs, the same fail-closed rule as `sprt_linux.py`'s manifest check.
- **The restart practice used so far** (abandon, then a fresh SPRT with a new seed) is valid, because the shutdown did not depend on the results. It only wastes the games already played.

## 3. Established tools

- **Fastchess** documents `-config file=config.json` with `stats=true` (resume with statistics), an autosave every 20 games, `start=` and `-srand`, and pair-based SPRT models. These capabilities come from its manual and were not demonstrated here: it is not installed on the bench host. Not verified: how a resume treats games in flight at the interruption, how the opening position is restored under `order=random`, and its log and PGN format against `match_validation.py`. Switching tools would change the qualified pipeline (adjudication, validation, provenance). It would need its own qualification and a new preregistration of the statistical model.
- **OpenBench and Fishtest** are resumable by design: workers submit batches of pairs to a server that holds the pentanomial counts. They bring a server, a database and workers, which is more infrastructure than one host needs.

## 4. Recommendation

The guarantees are achievable with Cute Chess 1.5.1 and the current tools by a thin segment supervisor. Its pattern already exists in `spsa_tune.py`, and Cute Chess, `sprt_linux.py`'s argument builder, `match_validation.py` and the LLR port are reused unchanged. Fastchess is the alternative if a move to a pair-based SPRT is wanted later for other reasons. Resumption alone does not justify that move.

**Scope.** One script, `tools/segmented_sprt.py`, with `prepare` (schedule file, manifest, ledger header), `run` and `resume`. Segment size 32 pairs (64 games, about 2.5 min at concurrency 6). Each segment launches `cutechess-cli` with `-games 64 -repeat` and the schedule offset, validates the segment, appends the ledger line, computes the cumulative LLR and stops at a bound or the cap. The existing stop file and hard stop are kept.

**Acceptance criteria.**
1. Unit tests: ledger replay, discard of an incomplete segment, refusal on any hash change, schedule offsets that never repeat a pair, and LLR equality with `cutechess_llr` on the counts of archived runs.
2. A recorded interruption drill on a short real run (stop mid-segment, resume). The ledger holds each segment once, and no opening pair repeats.
3. Agreement on one archived SPRT: replaying its counts in segments reaches the same boundary decision, within one segment of the original stopping point.
4. No change to bounds, model, settings or validation rules. Interrupted runs stay classified as they are today until a run completes through the supervisor.

**Effort.** About 1 to 1.5 days: the script and tests in a day, then the drill and the archived-run check (about 1 h of host time). Not authorized tonight.

**Value.** One interrupted SPRT so far cost 964 games (35 min) and a restart. Resumption matters most for long SPRTs near the cap (6 to 7 h), which are exactly the ones most likely to overlap a shutdown.
