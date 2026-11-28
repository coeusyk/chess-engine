# #268 Fixed-Node Search (`go nodes`) Implementation Plan

> **For agentic workers:** Keep changes scoped strictly to fixed-node search (`go nodes`), combined limits involving `nodes`, legal fallback, and `info.completed()` move-tracking hygiene. Leave pure timed/depth/mate `go` behavior untouched.

**Goal:** Support reproducible single-thread fixed-work search (`go nodes <N>`), aggregate multi-thread node budgeting across Lazy SMP workers, combined `nodes` + `depth`/clock/`ponder`/`infinite` stopping limits, and clean fallback/info hygiene without broadening into another UCI lifecycle rewrite.

**Architecture:** Introduce `SearchNodeBudget` in `engine-core` (unshared primitive mode for `Threads=1`, shared `AtomicLong` mode for Lazy SMP) and parse `GoLimits` cleanly in `UciApplication`. When no `nodes` token is specified, `nodeBudget` stays `null` and timed/depth/`mate` dispatch retains exact `a09303d` behavior.

**Tech Stack:** Java 21, `engine-core`, `engine-uci`, JUnit 5.

## Global Constraints

- Follow `AGENTS.md`: zero heap allocation inside `alphaBeta` or `quiescence`, preserve `NodeCountRegressionTest` depth-8 `nodesVisited` counts, preserve `GoRequestOriginTest` (`buildTimeManager("go nodes 100000", ...) == null`), and preserve all `#284`/`#335` single-owner `bestmove`, `hold`, and `ponderhit` invariants.
- Out of scope: `go mate <M>` distance-bounded mate search (still unimplemented; do not claim `go mate` support) and non-`nodes` timed search changes (`go movetime <= 0`, `go depth <D> movetime <T>`).

## Durable Execution Record

- **Approved revision and approval reference:** Plan revision 2 (scoped tightly after review to `go nodes`, aggregate Lazy SMP budget accounting, legal fallback, reproducibility semantics, and `info.completed()` hygiene; `go mate` and unrelated timed changes removed).
- **Slice progress and verification evidence:** The node budget, search and UCI integration, and test coverage are in PR #342. [Backend CI](https://github.com/coeusyk/chess-engine/actions/runs/46164417214) passed on `9fd6065` on GitHub-hosted Ubuntu.
- **Integrated verification and final review status:** The initial review notes were addressed in `75d5d93`. The independent read-only check of `75d5d93..9fd6065` passed. The test uses stdout history for protocol output and stderr diagnostics for helper drain. `UciApplication.java` is unchanged in that range.
- **Determinism boundary:** At `Threads=1`, fixed-work searches with identical starting state, options, and limits are repeatable. An external stop or a wall-clock limit can end the search sooner. With active Lazy SMP helpers, the shared budget caps aggregate nodes and the workers drain before returning. Scheduling can change the search output.
- **Outstanding work and next action:** PR #342 is a draft targeting `develop`. The local Maven run remains deferred while #337 occupies the host. Remote CI and review are the readiness evidence for this PR.

---

## Specification

### 1. Remaining Capability Gaps After `#284` / `#335`

Inspection of `UciApplication.java` and `Searcher.java` at `a09303d` shows:
1. **`go nodes <N>` is ignored:** The untimed branch falls back to `depth = 4` and never bounds node count.
2. **Aborted iteration callback overwrites `latestIterativeBestMove`:** `UciApplication.printInfoLine` assigns `latestIterativeBestMove = info.pv().get(0)` even when `!info.completed()`, risking replacement of an already completed depth's best move when a node or time limit cuts off a deeper iteration.
3. **Out of scope here (`go mate <M>`):** `go mate` also remains unimplemented as a distance-bounded mate search and is intentionally excluded from this change rather than misrepresented as supported by changing only a depth default.

### 2. Aggregate Node Accounting (`SearchNodeBudget`)

- **Accounted unit:** Every entry to `Searcher.alphaBeta(...)` and `Searcher.quiescence(...)` past the initial abort guard claims one node from `SearchNodeBudget`.
  - Counting both `alphaBeta` and `quiescence` entries (rather than post-prune `nodesVisited` alone) bounds total tactical search work including quiescence chains and TT/null-move subtrees.
  - `nodesVisited`, `quiescenceNodes`, `totalNodes`, and `NodeCountRegressionTest` remain untouched and bit-exact on all searches.
  - `info ... nodes <totalNodes>` continues reporting `Searcher`'s completed-depth main-thread `nodesVisited` (which is bounded above by aggregate budget `N`).
- **Consumption & exhaustion (`tryConsume()`):** Increments the counter and returns `true` while `used <= limit`, marking `exhausted = true` at `used >= limit` and returning `false` once `used > limit`. Non-positive CLI arguments (`nodes <= 0` or unparseable) clamp cleanly to `1` in `UciApplication.parseGoLimits`.
- **Inactive overhead:** When `nodes` is not supplied, `nodeBudget` is `null`. Hot paths check one `nodeBudget != null` branch (predicted not taken), performing zero allocations and zero counter writes.

### 3. Stopping Semantics & Legal Fallback

- **Hard stop:** Checked at `alphaBeta` entry (`!nodeBudget.tryConsume()`), `quiescence` entry (`!nodeBudget.tryConsume()`), and at the top of `searchRoot`'s move loop (`nodeBudget.isExhausted()`).
- **Soft stop:** Checked before starting each depth and after each completed depth in `Searcher.iterativeDeepening` (`nodeBudget.isExhausted()`), preventing a new depth from launching on an already-depleted budget.
- **Legal fallback (`go nodes 1` or immediate exhaustion):** If exhaustion happens before depth 1 finishes, `Searcher.iterativeDeepening` returns `partialBestMove != null ? partialBestMove : firstLegalRootMove(board)` (honoring `searchmoves`), and `UciApplication` falls back to `rootLegalMoves.get(0)`. Checkmated or stalemated positions still emit `bestmove 0000`.
- **Info hygiene:** `UciApplication.printInfoLine` updates `latestIterativeBestMove` only when `info.completed()` is true.

### 4. Reproducibility vs Lazy SMP Nondeterminism (`Threads=1` vs `Threads > 1`)

- **Single-threaded (`Threads=1`):** Uses `SearchNodeBudget.unshared(limit)` with plain primitive increments. Starting from a fresh or identical transposition table, identical position, and identical options, `go nodes <N>` is **reproducible and deterministic** (`depth`, `score`, `nodes`, `pv`, and `bestmove` match across runs).
- **Multi-threaded Lazy SMP (`Threads > 1` with `effectiveHelpers > 0`):** Main and helper threads share one `AtomicLong`-backed `SearchNodeBudget.shared(limit)`, capping total aggregate `alphaBeta + quiescence` entries across all threads to `<= limit` and draining all helpers in `finally`. Multi-threaded runs are **intentionally nondeterministic** across invocations because OS thread scheduling alters shared TT population order and helper consumption timing within the fixed aggregate budget.

### 5. Combined `go` Limits Involving `nodes`

- When `nodes` is present:
  - `depth <D>` caps `maxDepth = clamp(D, 1, MAX_SEARCH_DEPTH)`; otherwise `maxDepth = MAX_SEARCH_DEPTH` (so `go nodes <N>` does not stop at `depth = 4` or `64`).
  - `movetime` / `wtime` / `btime` / `ponder` / `infinite`: `timeManager` (unchanged via `buildTimeManager`) and `hold` (`awaitRelease`) run concurrently alongside `nodeBudget`; whichever work or clock budget exhausts first stops the search, and held searches (`ponder`, `infinite`) still wait for `stop` or `ponderhit` before emitting `bestmove`.
- When `nodes` is absent: timed (`maxDepth = 64`), `depth`, `infinite`, and bare `go` (`depth = 4`) retain exact `a09303d` behavior.

---

## Verification Commands (Post-`#337` SPRT)

```bash
mvn -B -pl engine-core,engine-uci -am test
```
