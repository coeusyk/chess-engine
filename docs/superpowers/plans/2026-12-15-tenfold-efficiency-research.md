# Research plan: tenfold search efficiency (2026-12-15)

Status: closed on 2026-12-17. The owner accepted the match, the reassessment and the addendum on outside methods, and then closed Challenge A and Challenge B permanently as active work. The rest of this paragraph records how the study ran. The plan was approved by the owner on 2026-12-15 with corrections, which this revision includes. All seven stages ran the same day with 13 agents. The report is `docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md`, and the review's confirmed findings are in it. The review ran once, read-only, on gpt-6.2-sol at medium effort and returned 11 findings, all acted on. The changed numbers were then recomputed and every cited repository file was found. The corrected text has not had a second review. The owner accepted the report on 2026-12-15 as a completed exploratory investigation and closed Challenge A. The report's first experiment had its own plan, `docs/superpowers/plans/2026-12-15-vex-time-odds-match.md`, which is closed too.

## Question

Two independent challenges. A negative answer to either is a valid result.

- **A, throughput.** Can Vex execute 10 times as many moves per second on one thread while searching the same tree?
- **B, compute.** Can Vex keep its playing strength with one tenth of its present time per move on one thread?

Out of scope: production code changes, builds, benchmarks, profiler runs, matches, commits, new issues, and an implementation roadmap.

## Definitions fixed before any idea is generated

| Item | Definition |
|---|---|
| Metric for A | Time to complete the same logical search tree, quiescence included. Reported NPS is not used, because counting every made move would raise it 4.39 times with no work saved. Moves made per second is not used either, because it would penalize a design that avoids board updates. |
| Equivalence for A | Three levels, reported separately. Level 1: equal node totals and results on the 31 position signature, which is necessary and proves little. Level 2: an equal hash of the ordered node trace (position, depth, window, move, returned score) over a broad corpus. Level 3: an argument from the source that every decision reads the same inputs. "Search-tree equivalent" needs levels 2 and 3. |
| Metric for B | Elo of the candidate at one tenth of the time against current Vex at full time, same host, one thread. A change that shortens time to depth by changing the tree belongs here, since only strength can judge it. |
| Criterion for B | Non-inferiority with a margin fixed in advance. The proposed margin is 10 Elo: H0 is a loss of 10 Elo or more, H1 is a smaller loss or none. The one-sided error is 5 percent and the power 90 percent at a true difference of zero. The analysis uses paired openings and pair (pentanomial) variance. A non-significant difference is not evidence of equality. The test needs a sensitivity control: current Vex at one tenth of the time must lose to itself at full time by clearly more than the margin, or the match cannot detect what it claims to exclude. The sample size is computed in the report from recorded draw rates. |
| Budget | All compute during play counts, including any other device. Offline compute is allowed, with its cost and its memory footprint at play time stated. |
| Evidence classes | Measured, bound, estimate, speculation. Every number in the report carries one. |

## What the record already says

| Fact | Value | Class |
|---|---|---|
| Speed, native, depth 13, build of 2026-12-07 (#434) | 475,253 counted nodes per second | Measured |
| Made moves per counted node (#473) | 4.39 | Measured |
| Made moves per second | about 2.1 million, or 480 ns each | Estimate, combines two builds |
| Target for A | about 21 million per second, or 48 ns each | Derived from the estimate |
| Largest self time in the profile | `alphaBeta`, 11.0 percent. Removing it entirely gives 1.12x | Measured share, bound |
| All evaluation, inclusive | 21.1 percent. Removing it entirely gives 1.27x | Measured share, bound |
| The 20 largest self times together | 69.2 percent. Removing all of them gives 3.2x | Measured share, bound |
| Elo cost of a tenfold time reduction for Vex | No measurement found in the repository | Gap |
| Throughput of other engines on this host | No record found so far | Gap |

This is provisional evidence. The profile has 717 samples and predates #471 and #473, so a share near 11 percent carries about 2 points of sampling error, and the per-move times combine different builds.

The bounds above are component bounds: they limit a change confined to the named functions. They are not architectural bounds. A redesign can remove downstream work that the profile attributes to other functions, so its bound comes from all the work it makes unnecessary, less the work it adds. They say nothing about B.

The curated engineering notes were searched for throughput, NNUE, incremental evaluation and transposition-table topics. Nothing matched.

## Stages

Each workflow stays under five agents. The coordinator reads the result of each before starting the next.

| Stage | Agents | Work | Output |
|---|---|---|---|
| 1. Generate | 4, plus the coordinator | Independent ideas, no grading. Lenses: the machine, information per unit of compute, the decision problem itself, transfer from other disciplines. The last two are not shown the architecture. The coordinator writes its own list before opening theirs. | 4 to 8 hypotheses per investigator, each with mechanism, assumptions and a disproof condition |
| 2. Evidence (in parallel with 1) | 3 | Repository record and ledger of earlier experiments; other engines and measured speeds; literature on strength against compute, search limits and CPU limits | Sourced findings, plus a list of what was not found |
| 3. Cluster | Coordinator | Group by mechanism, keep the original ids, record every merge. Nothing is dropped here. | One hypothesis list |
| 4. Challenge | 3 | Each critic attacks the whole list through one lens: cost model; prior art and duplication; correctness and strength against the source | One verdict per hypothesis per lens |
| 5. Reopen | 1, plus 1 critic if something new appears | Looks for missed mechanisms and combinations once the evidence is visible | New hypotheses, or none |
| 6. Judge | Coordinator | Resolve disagreements by checking the cited source, compute ceilings, choose the strongest survivor, design its smallest falsifying experiment | Draft report |
| 7. Review | 1 | One read-only Codex review of the draft under the current reviewer preference | Confirmed findings resolved |

Upper limit: 13 agents, the review included. No agent runs more than once, except to replace one that fails.

## Combination cost model

One baseline is used throughout: total time is the sum of `t_i` over work categories. An intervention changes each `t_i` and adds its own overhead. A combination is computed by recomputing that sum, not by multiplying separate factors. Work removed by two ideas counts once, and an idea that depends on another is not counted without it. Where the tree changes, time is nodes times cost per node, and the cost per node is recomputed for the new mix of nodes, since pruning removes the cheap nodes first.

## Elimination rules

A hypothesis is eliminated only for a checkable reason:

1. It exists in Vex, or an equivalent was measured and rejected there.
2. The gain comes from what is counted.
3. A concrete position, state, measurement or derivation contradicts its mechanism. A guard that is only probably correct does not repair it.
4. The evidence shows it costs more strength than the compute returns.

An unsupported number is struck out and marked as unsupported. It does not falsify the mechanism. A hypothesis with a defensible rationale and a falsifiable prediction stays, as undetermined if necessary, even without a precedent or a measurement.

A hypothesis below 3x is kept as a possible building block until the combination analysis is complete. After that analysis, a bound of 10x or more counts as an order-of-magnitude candidate, and a bound from 3x to 10x is reported as large but short of the goal. Being unusual, or needing a rewrite, is not grounds for elimination. Feasibility still needs evidence. The premise of each challenge is attacked as hard as the proposals.

## Stopping rules

- Stop after stage 5. There is no second reopened round.
- Skip stage 5 if the stage 4 critics name no gap and no combination worth testing.
- If nothing reaches a 10x bound, the report says that no credible order-of-magnitude opportunity was found, and names the strongest smaller one.
- If the conclusion depends on a measurement that does not exist, the work stops there and the measurement is proposed with its cost. It is not run.

## Falsifying experiment

The design for the strongest survivor states the hypothesis, the unit of replication, the control, the one response that decides it, the threshold fixed in advance, the confounders, the compute cost, and the result that would end the line of work. It is designed, not run. Native profiling, benchmarks and matches keep their usual approval.

## Deliverable and acceptance

One report, left uncommitted at `docs/engineering/investigations/2026-12-15-tenfold-efficiency-research.md`. It is complete when:

- A and B each have an explicit verdict.
- Every number carries its evidence class and source.
- Every generated hypothesis appears with its outcome and reason, the eliminated ones included.
- The strongest opportunity is stated with why it survives, what would invalidate it, its falsifying experiment, and whether further investment is justified.
- `git status` shows only this plan and the report as new files.

## Known limits

- All investigators and critics ran on one smaller model. The larger model did the coordinator work only: its own idea list, clustering, ceilings, judgment and experiment design. Running one investigator on the larger model was considered and not done.
- All investigators receive the project instructions automatically, so the two investigators who are not shown the architecture are only partly blind.
- Hardware counter data (cache misses, branch mispredictions, instructions per cycle) was not found in the scouting pass. Cost models will use published latencies unless the evidence stage finds some.
