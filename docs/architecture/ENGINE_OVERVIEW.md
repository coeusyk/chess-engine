# Vex engine architecture

Vex is a Java chess engine. It can receive positions and search limits through the Universal Chess Interface (UCI), expose game and analysis operations through a separate HTTP wrapper, or run directly through the core Java API. A search returns a legal move and, when available, a principal variation (PV), the continuation it currently expects both sides to play.

## Module boundaries

```mermaid
flowchart LR
    GUI["UCI client"] --> UCI["engine-uci"]
    HTTP["HTTP client"] --> API["chess-engine-api"]
    UCI --> Core["engine-core"]
    API --> Core
    Tuner["engine-tuner"] --> Core
    Trainer["Python trainer"] --> File["Vex .nnue artifact"]
    File --> UCI
```

| Component | Responsibility |
| --- | --- |
| [engine-core](../../engine-core) | Position state, legal moves, search, evaluation, and interfaces for books and tablebases. |
| [engine-uci](../../engine-uci) | Protocol parsing, engine options, search lifetime, helper threads, and search reporting. |
| [chess-engine-api](../../chess-engine-api) | Spring Boot game and analysis endpoints that call the Java core. |
| [engine-tuner](../../engine-tuner) | Offline optimization and validation of Classical evaluation parameters. |
| [trainer](../../trainer/README.md) | Offline Python dataset preparation, NNUE training, quantization, and artifact validation. |

The UCI process runs on Java. A compatible exported network can be loaded from disk. PyTorch and an optional Stockfish labeling process belong to the offline workflow.

## Position state and legal moves

[Board](../../engine-core/src/main/java/coeusyk/game/chess/core/models/Board.java) maintains 64-bit bitboards for each piece type and color, occupancy masks, side to move, castling rights, the en passant square, clocks, and position history. A bitboard stores one bit per square, so operations such as intersecting attacks with enemy occupancy use integer masks. [AttackTables](../../engine-core/src/main/java/coeusyk/game/chess/core/bitboard/AttackTables.java) supplies fixed attack masks. [MagicBitboards](../../engine-core/src/main/java/coeusyk/game/chess/core/bitboard/MagicBitboards.java) maps relevant blockers to precomputed rook and bishop attacks. The same attack primitives support legality, move ordering, and evaluation.

[MovesGenerator](../../engine-core/src/main/java/coeusyk/game/chess/core/movegen/MovesGenerator.java) writes packed [Move](../../engine-core/src/main/java/coeusyk/game/chess/core/models/Move.java) values into caller-owned buffers on the search path. It generates candidates and filters them for king safety. With no check or relevant pin, an ordinary non-king move can take the fast path. Check evasions, king moves, castling, en passant, and moves from pinned squares take the verification path. En passant is a useful example. The captured pawn disappears from a different square than the destination, so a move that looks safe from the destination alone can expose a rook line to the moving side's king.

The search reuses one mutable board per searcher. Making a move updates piece and position state, including incremental material and piece-square scores and the [Zobrist key](../../engine-core/src/main/java/coeusyk/game/chess/core/bitboard/ZobristHash.java). Unmaking restores state from a preallocated stack. Search calls evaluation lifecycle hooks around its own make and unmake operations so an incremental evaluator sees the same position as the board.

## From a UCI position to a best move

[UciApplication](../../engine-uci/src/main/java/coeusyk/game/chess/uci/UciApplication.java) builds a root from `position startpos` or `position fen` and applies any supplied move list. Keeping the move list matters for repetition, since a FEN alone has no record of earlier occurrences. For a search, UCI freezes a root snapshot and resolves the evaluator and limits. In paths where the relevant options apply, an eligible opening-book move, a tablebase result, or a forced move can answer without a normal root search. With no legal moves, UCI can report `bestmove 0000`.

```mermaid
flowchart TD
    Root["Root snapshot and search limits"] --> Depth["Search next depth"]
    Depth --> Order["Generate and order legal root moves"]
    Order --> Search["Search children with alpha-beta and PVS"]
    Search --> Leaf["Evaluate or extend tactical frontier"]
    Leaf --> Search
    Search --> Finish{"Iteration complete?"}
    Finish -->|Yes| Save["Save move, score, and PV"]
    Save --> More{"Budget remains?"}
    More -->|Yes| Depth
    More -->|No| Result["Return best available legal move"]
    Finish -->|Interrupted| Result
```

[Searcher](../../engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java) uses **iterative deepening**. It searches progressively deeper and carries the previous result forward as a move-ordering hint. The completed iteration supplies a usable result if the next depth runs out of budget. Early interruption can fall back to a legal root move. At suitable depths, an **aspiration window** starts the main line close to its previous score. If the score falls outside the window, the root search widens it and retries. `MultiPV` finds additional lines by excluding already selected root moves from subsequent passes at that depth.

### How the tree is searched

**Negamax with alpha-beta bounds.** Scores are relative to the side to move, so a parent's score for a continuation is the negation of the child's score. Alpha is the best lower bound found so far and beta is the threshold sufficient for a cutoff. Once a move reaches beta, the caller already has the evidence it needs and the other moves need no search at that node.

**Move ordering.** [MoveOrderer](../../engine-core/src/main/java/coeusyk/game/chess/core/search/MoveOrderer.java) favors the transposition-table move, promising tactical moves, killer moves that recently caused a cutoff at the same ply, and quiet moves with productive history. [Static exchange evaluation](../../engine-core/src/main/java/coeusyk/game/chess/core/search/StaticExchangeEvaluator.java) estimates the material outcome of alternating captures on one square. That helps distinguish an apparently valuable capture from one that loses material to recaptures. Ordering makes useful bounds arrive sooner. Search reductions and pruning use that order to decide where to spend work.

**Principal variation search.** Vex derives PV status from window width. The first child receives the incoming window. Later siblings initially get a one-point window, which tests whether they can improve alpha. A reduced late move that clears alpha gets a full-depth null-window check. At a PV node, a verified score strictly inside the current window gets a full-window re-search. At the root, later moves start with a full-depth one-point probe and get a full-window re-search if they score inside the window. The [Phase 21 report](research/phase21-closure.md) records the implementation and the evidence for this policy.

**Selective search.** Late move reductions spend less initial depth on eligible late quiet moves. Null-move pruning tries passing the turn in positions that meet its guards. A reduced search that still reaches beta offers evidence for a cutoff. At shallow eligible nodes, razoring tests a weak static evaluation with quiescence and futility pruning can skip quiet moves whose estimated gain is too small to improve alpha. Check extensions and a guarded singular extension spend extra depth where evasions or a standout table move merit verification. These tests have different eligibility rules, including checks on search depth, the window, and tactical conditions.

**Quiescence search.** At the normal depth frontier, a static score can be misleading if a capture is about to be recaptured. Outside check, Vex starts with the static score as a stand-pat bound and considers tactical moves, including captures and queen promotions. It stages non-pawn captures before deferred pawn moves and uses exchange and delta filters where applicable. In check, it searches legal evasions without a stand-pat option. This keeps many unstable exchanges from being scored halfway through the sequence.

### Caches, history, and draw handling

The [transposition table](../../engine-core/src/main/java/coeusyk/game/chess/core/search/TranspositionTable.java) stores a move, depth, score, bound type, and generation. An exact score or a sufficient lower or upper bound can save a search at the required depth. A shallower entry can still supply an ordering hint. Mate scores are adjusted for search ply on storage and lookup so a cached position is usable at a different distance from the root. The table favors depth on fresh same-key replacements and permits stale entries to be replaced.

The ordinary position key includes piece placement, side to move, castling and en passant state. It does not include the halfmove clock or the path taken to the position. Search checks its own repetition and fifty-move draws before using cached bounds. The repetition check distinguishes a cycle in the current search line from the third occurrence across game history and the line. Near the fifty-move boundary, a table entry whose depth makes its score sensitive to the omitted clock can still order moves, while its score is withheld. Repetition deeper in a reused line remains history-sensitive. The engine clears the shared table for a new game and when the effective evaluator changes.

### Time, nodes, and parallel search

[TimeManager](../../engine-core/src/main/java/coeusyk/game/chess/core/search/TimeManager.java) uses the remaining clock, increment, move overhead, and timing context to set soft and hard limits. The soft limit governs whether to start another iteration and can respond to best-move stability. The hard limit is checked inside the tree. Fixed depth limits the iteration depth. `go nodes` caps entries to alpha-beta and quiescence through [SearchNodeBudget](../../engine-core/src/main/java/coeusyk/game/chess/core/search/SearchNodeBudget.java), including retries and reduced searches. The cap excludes root orchestration and need not match reported main-search counters. A clock, depth limit, or `stop` can end the search sooner.

For example, a UCI client can send these lines to search a familiar position under a fixed work cap.

```text
setoption name Threads value 1
isready
position startpos moves e2e4 e7e5
go nodes 5000
```

A fixed-work single-thread search is repeatable with the same position history, options, and starting transposition state. With **Lazy SMP**, the main search and available helpers perform overlapping iterative deepening with private board and search state. Helpers can start at different depths. They share table entries, so a helper's move or bound can help the main search, while thread scheduling can change which entries arrive in time to be useful.

```mermaid
flowchart LR
    Root["Root snapshot"] --> Main["Main searcher"]
    Root --> Helpers["Helper searchers"]
    Main <--> TT["Shared transposition table"]
    Helpers <--> TT
    Main --> Budget["Shared node cap when requested"]
    Helpers --> Budget
    Main --> Result["UCI result"]
```

The shared table uses atomics. It stores a check word derived from both key and packed data so a mismatched pair from concurrent access ordinarily fails the key check. When helpers are active, `go nodes` uses an atomic aggregate budget across all searchers. Each search owns its mutable evaluator state. The main worker owns the protocol result and emits it once, then joins its helpers before the session becomes idle. That drain boundary matters when the next command changes shared state. Pondering and infinite search can hold a finished result until the appropriate release command.

## Evaluation

Both evaluators implement [EvaluatorStrategy](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/EvaluatorStrategy.java). Search sees a mover-relative score and uses the same tree machinery for either mode.

### Classical

The hand-written [ClassicalEvaluator](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/ClassicalEvaluator.java) delegates to [Evaluator](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/Evaluator.java). Material and piece-square tables provide the incrementally maintained base score. Mobility, pawn structure, king safety, piece placement, tempo, and endgame mop-up terms adjust it. Middlegame and endgame values are blended according to a material-derived phase. This allows a term such as king placement to carry a different weight in an endgame than it does in a fuller position. King and pawn against king is the one ending with exact knowledge: [Kpk](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/Kpk.java) reads win or draw from an embedded 24 KB table. It stores no distances and knows nothing about the fifty-move clock, which stays with the search.

The pawn-structure cache keys off the pawn placement, allowing positions with different non-pawn moves to reuse the same computation. King attack and mobility calculations share a pass over the pieces. Mirror-symmetry regression tests guard the color and perspective conventions.

### Incremental NNUE

[NnueEvaluator](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/nnue/NnueEvaluator.java) runs a quantized feed-forward model. [FeatureExtractor](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/nnue/FeatureExtractor.java) uses 768 binary feature slots per perspective, covering six piece types, two relative colors and 64 squares. Black's view mirrors ranks and uses the same relative-color layout. Each accumulator is a hidden-layer bias plus the sum of weight rows for occupied feature slots.

At the root the evaluator rebuilds both accumulators. For a child it copies the parent's two vectors into preallocated stack slots and applies only the changed feature rows. For `e2e4`, it subtracts the departing pawn feature and adds the arriving one in both views. Captures, promotions, en passant and castling add their own deltas. Because the features are independent of king location, even a king move is a local change. Unmake restores the parent slot. A null move keeps piece features unchanged but changes which perspective is presented first.

At evaluation time, Vex orders the accumulators as side to move and opponent, clips activations to the quantized ReLU range, and applies the output weights and bias before scaling the result to a search score. [NnueNetwork](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/nnue/NnueNetwork.java) loads and validates the immutable binary model. Mutable stacks belong to each searcher. The [int16 arithmetic](../adr/ADR-002-int16-canonical-inference.md), [copy-per-ply stack](../adr/ADR-003-copy-per-ply-accumulator-stack.md), [lifecycle hooks](../adr/ADR-004-evaluator-lifecycle-hooks.md), and [ownership boundary](../adr/ADR-009-nnue-evaluator-ownership.md) are explicit Vex design choices.

### Java Vector API and operator checks

With `jdk.incubator.vector` available, [NnueAccumulatorVectorOps](../../engine-core/src/main/java/coeusyk/game/chess/core/eval/nnue/NnueAccumulatorVectorOps.java) adds or subtracts multiple feature weights per instruction, with a scalar tail for leftover elements. The output dot product uses the vector path only when a bound on the weights ensures exact accumulation in integer lanes. Otherwise the scalar path uses wide arithmetic. The module is optional at runtime, and tests check scalar and vector agreement and exercise widths that enter the vector loop.

The UCI engine uses NNUE with the bundled Empyrean I unless `EvalType` says `Classical`, with and without the vector module. `EvalFile` names another compatible file. An engine that cannot load the network it needs ends with status 2 and a diagnostic, and never falls back to Classical. A `Searcher` that gets no evaluator, as in the REST module and the tuner, still uses Classical. `StrictNnue` is still accepted so existing launchers keep working, and it only adds the same exit for an unknown `EvalType` value. The `eval` command reports the static score. With `NnueDebug` enabled, `nnue verify` compares the incremental accumulator against a rebuild. [Strict NNUE preflight](../engineering/investigations/2026-11-27-nnue-strict-mode.md) documents the checks used when evaluator identity matters to an experiment.

## Offline training and tuning

The [trainer](../../trainer/README.md) uses the same feature layout and side-to-move label convention as the engine. It can acquire public evaluations, build quiet-position labels with an optional Stockfish reference, and consume supported self-play datasets. Python trains the float model, saves periodic and final checkpoints with experiment metadata, then quantizes and exports the Vex format with provenance. Stockfish is a reference for some datasets and diagnostics. The engine chooses moves from its own search and evaluation.

Export validation checks artifact and score behavior. Feature and inference parity checks pin the Python and Java implementations to the same convention. Held-out score agreement, quantization error, score orientation, and scale are useful for catching errors before matches. These checks answer different questions from how often the engine wins. See the [trainer architecture](NNUE_TRAINER_ARCHITECTURE.md) for the contracts and detailed workflow.

The [Classical tuner entry point](../../engine-tuner/src/main/java/coeusyk/game/chess/tuner/TunerMain.java) is a separate Java pipeline. It parses positions and labels, fits a Texel-style score-to-outcome mapping and adjusts selected evaluator parameters. It supports Adam, coordinate descent, and L-BFGS. It can keep mirrored twins together during partitioning and records convergence and validation results. Core-versus-tuner parity tests help catch divergence between the tuning representation and production evaluation. Fitted parameters still need review and play evidence before changing a production default.

## Validation and limits of the evidence

| Check | What it establishes |
| --- | --- |
| [Perft](../../engine-core/src/main/java/coeusyk/game/chess/core/movegen/Perft.java) and unit tests | Known legal-move tree counts and focused rules, state and evaluation invariants. |
| Search, UCI and evaluator regression tests | Legal principal variations, budget and lifecycle behavior, tactical cases, scalar and SIMD paths, and Java/Python parity. |
| Fixed-depth and fixed-node checks | Repeatable work or decision comparisons under a specified configuration. Node counts and elapsed time answer different questions. |
| Throughput benchmarks | Work and time for a specified binary, corpus, depth, JVM, evaluator, hardware and thread count. Compare like configurations. |
| Paired matches and sequential probability ratio tests (SPRT) | Relative strength under recorded openings, time control, thread settings and hypotheses. They do not establish universal Elo. |

The [Phase 21 closure](research/phase21-closure.md) provides an end-to-end example. The deterministic stage used 31 positions at depth 13, plus five depth-8 references with a fresh searcher and a 16 MB table for each search. A separate native Windows stage assessed throughput. The accepted paired SPRT used Classical engines with one thread each at 5 seconds plus 0.05 seconds per move, with hypotheses of 0 and 10 Elo and 5% error rates on each side. It accepted the upper hypothesis after 13,118 scored games with an estimated relative difference of +6.6 ± 4.6 Elo. That estimate belongs to those builds and conditions.

Empyrean I became the default evaluator on the evidence of [Phase 26](../../dev-entries/phase-26.md), and Classical stays selectable and is the reference of the recorded benchmark series. The older [NNUE strength assessment](../engineering/investigations/2026-11-27-nnue-strength-assessment.md) is about the networks before it. See the [NNUE PRD](../NNUE_PRD.md) for the scope of that system and the [project README](../../README.md) for build and UCI commands.
