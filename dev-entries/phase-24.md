# Phase 24. Production Parameter Optimization

Opened 2026-12-10 by the owner. Phase 23 (External Strength Calibration) keeps its historical scope and its record in `dev-entries/phase-23.md`; the work already approved under it (the v0.8.0 release, the #469 SPRT, the runtime qualification of #471, #473 and #474 under Flux #400, and the remaining Parallax searches) finishes there.

## Plan

**Objective.** Validated production parameter improvements, produced by the tuning tools that were qualified in Phase 23 (SPSA under #410, production-ranked Texel selection under #411) and accepted only through native strength tests.

**Campaigns.**

- #480, production SPSA of four pruning and reduction constants (`LMR_LOG_DIVISOR_X100`, `RFP_MARGIN`, `FUTILITY_MARGIN_DEPTH_1`, `RAZOR_MARGIN_DEPTH_1`), under Horizon (#401). Settings and acceptance as specified in `docs/engineering/2026-12-09-next-tuning-and-evaluation-work.md` section 1 and in #480.
- #481, production Classical Texel campaign for the supported scalar evaluation groups on corpus `classical-2026-12-08`, under Equilibrium (#403). Offline stages 0 to 4 first; game testing only after the offline results are reported and approved.

**Order.** The Texel offline stages run first because they are cheap, then the SPSA tuning run, then the strength tests of each candidate, one compute workload at a time.

**Baseline.** One frozen integrated develop baseline for both campaigns, fixed after the Phase 23 queue above: engine commit, jar SHA-256 and the values of every exposed parameter, recorded in #480 and #481 before either campaign starts. Both campaigns produce candidates against it without changing production.

**Acceptance.** Per candidate: native Windows SPRT [0, 5], alpha = beta = 0.05, cap 10,000 games, 5+0.05, Threads=1, Hash 16, `8moves_v3.epd`, a fresh seed; then, only on H1, 400 games at 60+0.6 under the numeric rule fixed in #480 (complete run and a score of at least 50.0 percent); correctness suites and the paired native time to depth as a slowdown guard. If both campaigns yield accepted candidates, their interaction is assessed and the combined configuration validated before both are promoted.

**Boundaries.** No tuned parameter is merged without owner approval. No new tuning framework, no broad research campaign, no speculative tuning group, no strength match outside an approved window. A campaign is repeated only when a baseline change is shown to invalidate its result. The structural candidates #469, #470, #472, #475 and #476 stay recoverable and unmerged and are not rerun against the new baseline automatically. The confirmation archive `singular-296` is read once, for the frozen Texel candidate, as supporting evidence only.

**Exit.** Each campaign ends with a promoted parameter set or a recorded null result, and the phase closes on that outcome.
