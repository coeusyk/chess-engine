# Playing-strength assessment and roadmap (2026-12-02)

Read-only research. No code was changed and no bench, match, tuning or training run was started. All file and line references are to branch `phase/22-classical-screen` (develop plus the four screen commits), not to whatever branch happens to be checked out. Claims are marked Verified when I read them in the code or in a recorded result, and Hypothesis when they are my inference. I give no Elo predictions for Vex. Where a magnitude is quoted it is another engine's own published ablation figure and is labelled as such.

## 1. Short version

The largest untested headroom is in the search, and most of it is plain absence. Vex has null move, table-driven LMR, depth 1 to 2 futility and razoring, basic singular extensions and a butterfly-style history. It has no reverse futility pruning, no late move pruning, no internal iterative reduction, no ProbCut, no history malus, no continuation or capture history, no transposition table use in quiescence and no stored static eval. Phase 21 listed RFP, LMP, IIR, ProbCut, new history tables and time management as deferred, so none of this has a rejection on record.

The corpus mismatch is a supported contributor to the Classical tuning result, not a proven sole cause. The tuner fits a foreign endgame-heavy corpus and the gain is real on that corpus and negative on Vex's own games. A search interaction (section 4.1) is an open competing explanation. More optimizer work on the same data will not change the corpus side of that.

The NNUE screen says nothing about the architecture. All 11 networks were trained on at most about 43k positions with roughly 24% of labels sign-inverted. A corrected-label data ladder costs about an hour of CPU and about 420 games, and it is the cheapest high-information experiment available anywhere in the project.

## 2. Test rig and what past results can support

Verified from the dev entries and research docs:

- Current practice is 5+0.05, Threads=1, Hash 16 MB, concurrency 6, `noob_3moves.epd`, at roughly 1,800 games per hour (Phase 21 Stage 6 played 13,123 games in 7 h 13 min).
- At that time control the first-move budget is `5000/40 + 37 - 30 = 132 ms` soft and 234 ms hard (`TimeManager.java:110-118`). At about 395k NPS that is on the order of 50k nodes per move. Search depth at this time control is not recorded anywhere.
- There is no external rating anchor. Every strength number is self-play against the previous Vex.
- Most search parameters merged in Phase 13 and 14 rest on runs that cannot support them: C-4 gained more than 100 Elo for a singular margin offset of both -10 and +10, C-5 gained more than 70 for a null-move threshold of both 2 and 4, C-6 (correction history) went H1, H0 and H1 again on 20 games, and A-4 compared jars from different baselines. Those tests used [0, 50] bounds, sometimes two threads, and stopped at 59 to 100 games. I treat every one of those constants as untuned.
- The Texel rejections from Phase 8 to 14 predate the tuner parity fix (308 of 311 positions differed, mean 26.7 cp) and predate the material-table sync fix in `apply-tuned-params.ps1`. They are not evidence against tuning as a method.
- Results that do hold: corrected zero-window PVS (+6.6 +/- 4.6, 13,118 games), pin-aware SEE non-regression, the #290 depth-preferred replacement rejection (-1.7, 3,552 games), and the Phase 22 screens as bounds only.

Two consequences for anything proposed below. A 400-game screen has a 95% half-width of about 28 Elo, so it can only catch gross regressions. And because node savings at fixed depth did not predict Elo for #290 or for the Phase 17 PVS attempt, a fixed-depth node count is a sanity signal that gets reported with the evidence. It is not a pass or fail gate and never an acceptance test.

Proposed acceptance protocol for every search item here: one isolated change per SPRT, bounds [0, 5] for additions and [-5, 0] for simplifications, alpha and beta 0.05, the Stage 6 match settings, and the established SPRT stopping rules with no extra minimum game count. At the recorded throughput a decision typically takes 3 to 8 hours.

## 3. Search

### 3.1 What exists against a reference

Verified in `engine-core/src/main/java/coeusyk/game/chess/core/search/Searcher.java` and `MoveOrderer.java`. The Ethereal column is from `search.c`, `search.h` and `history.c` on its master branch. The Elo figures in that column are Ethereal's own ablation notes in the source ("All elo estimates as of Ethereal 11.80, @ 12s+0.12 @ 1.275mnps"). They show which techniques carry weight in a mature engine. They are not predictions for Vex.

| Technique | Vex | Ethereal reference |
|---|---|---|
| Reverse futility pruning | absent | depth <= 8, margin 65 per ply, improving-aware (noted ~32) |
| Null move | depth >= 4, R = 2, or 3 above depth 6, also runs in PV nodes, returns beta (`:1211-1239`, `:1547-1560`) | depth >= 2, `R = 4 + depth/5 + min(3, (eval-beta)/191)`, non-PV only, TT guard (noted ~93) |
| Late move pruning | absent | depth <= 8, count table by improving (noted ~80) |
| Futility pruning | depth 1 and 2 only, margins 150 and 300, applied after `makeMove` (`:1338`, `:1581-1601`) | by LMR depth up to 8, history-gated |
| SEE pruning | losing captures at depth <= 2 only (`:1603-1618`) | depth <= 10, quiet and noisy margins, history-adjusted (noted ~42) |
| LMR | quiets from the fifth move, depth >= 3, `1 + ln(d)ln(m)/1.7`, plus 1 when not improving, no history, same in PV and non-PV (`:1361-1366`, `:1640-1657`, `:1739-1754`) | `0.78 + ln(d)ln(m)/2.47`, plus non-PV, plus not improving, minus `hist/6167`, noisy LMR separately (noted ~249) |
| Quiet history | `int[7][64]` by piece type and target square, no side index, bonus `depth*depth` on cutoff only, no malus, no bound, discarded every `go` (`:176`, `:2301-2314`, `UciApplication.java:1094`) | side-aware butterfly plus counter-move and follow-up history, gravity update with malus (noted ~760 for all history updates together) |
| Capture ordering | SEE on every capture at every node, MVV-LVA plus SEE (`MoveOrderer.java:238-244`) | staged picker, capture history, lazy SEE |
| IIR or IID | absent | depth >= 7 on PV or cut nodes without a usable TT move |
| ProbCut | absent | depth >= 5, margin 100 (noted ~9) |
| Singular extension | depth >= 8, margin `8*depth - 10`, single extension only (`:1659-1737`) | double extension, multi-cut and negative extension |
| Quiescence | captures unsorted, pawn captures searched last, no TT, hard cap at 6 plies (`:1935-2134`) | TT probe and store, staged noisy picker with SEE threshold |
| Static eval in TT | not stored | stored, reused |
| Correction history | integrator with a clamp, pawn key without colour, rebuilt every `go` (`:1185-1188`, `:1535-1541`) | n/a in Ethereal; modern engines use a bounded moving average |
| Aborted iteration | discarded whole (`:686-693`) | root results usable at any time (Obsidian `search.cpp` states this in a comment) |

Open issue #267 already records the correction-history, quiescence-ordering and history defects as confirmed and untested. I am not re-reporting them as discoveries. What follows is which of them, and which of the absences, I think are worth rig time first, and why.

### 3.2 Reverse futility pruning (missing)

Current implementation. Between the TT probe and the move loop a non-PV node can be cut by razoring at depth 1 to 2 (`canApplyRazoring`, `:1562-1579`) or by null move at depth >= 4 (`canApplyNullMove`, `:1547-1560`). Nothing else exists.

Limitation. A non-PV node at depth 1 to 3 whose static eval is far above beta has no cheap exit. Depth 1 to 3 is below the null-move threshold, so such a node generates and sorts every legal move, runs SEE on every capture, and searches until some move fails high. At depth 4 and above the only exit is a null-move search of depth 1 or more. With roughly 50k nodes per move, the depth 1 to 3 layer is most of the main tree.

Proposal. `if (!isPvNode && !inCheck && !isMateWindow && depth <= D && staticEval - M * (depth - improving) >= beta) return staticEval;` placed before null move. Start from D = 6 and M = 80. Ethereal's 65 is for a tuned eval and Vex's is noisier, so begin wider.

Minimal experiment. One SPRT with the single condition added. Before the match, run the search regression positions and the bench as a sanity check that no pinned best move changes for a reason other than depth. If H1, one follow-up SPRT at M = 65.

Terminal positions. The draw checks at the top of the node cover insufficient material, the fifty-move rule and repetition only. Stalemate is found only after move generation, and the check-mate case needs the side to move to be in check, which RFP already excludes. A node that is stalemated but statically far above beta would therefore be returned as a win by an unguarded RFP. The candidate must confirm that at least one legal move exists before it cuts, and carry a behavioral regression for it.

Risks and prerequisites. The margin is in centipawns and the eval is about to change (the D candidate moves `TEMPO` from 17 to 30, which adds a side-to-move swing to exactly the quantity this test reads). Run it against whichever eval is the baseline at the time and re-check the margin if the eval lands later. The static eval at this point already includes the correction-history term, which in its current form is close to a +/- 32 cp sign bit (section 3.6). If RFP fails, rerun it reading `staticEvalRaw` before concluding anything.

Acceptance. H1 at [0, 5].

### 3.3 Quiet history rebuild, then the things that depend on it

Current implementation. `historyHeuristic[pieceType][to]`, written only at `:1511` with `depth*depth`, read only for ordering (`MoveOrderer.java:253-258`). `UciApplication.java:1094` constructs a new `Searcher` for every `go`, so the table, the killers and the correction history start from zero on every move. The comment at `UciApplication.java:284` confirms that this is the intended reset mechanism.

Limitation, three separate mechanisms:

1. No side index. White's knight reaching f3 raises the score of a black knight move to f3. Good squares for the two sides are vertically mirrored, so half of what is written is noise for whoever reads it.
2. Bonus only. A quiet that is searched early and fails to cut is never penalised, so the table records how often a move type was the cutter, not how reliable it is. Late move pruning and history-aware LMR both need the second quantity.
3. Cold start every move. At about 50k nodes per move the table has to be relearned inside the same search that needs it. The position after two plies shares almost all of its quiet-move structure with the previous one.

Issue #267 also notes the missing bound. With the per-`go` reset that only matters in long searches, but it becomes a real hazard the moment the table is kept between moves, so persistence and a bounded update have to land together.

Proposal. Replace the table with `[side][from][to]` (or `[side][piece][to]`), updated with the standard gravity form `h += bonus - h * |bonus| / MAX`, applying the bonus to the cutoff move and the same magnitude as a malus to the quiets searched before it at that node. Keep the tables alive for the game and clear them on `ucinewgame`. Halve them between moves if a pure carry-over tests worse.

Minimal experiment. First a zero-game check: bench node count and the already logged `firstMoveCutoff%` at depth 13, old against new. A pure ordering improvement would be expected to lower nodes at fixed depth, so a rise is a reason to re-read the implementation. It is not a correctness requirement, because ordering interacts with LMR, pruning and table contents, and fixed depth ignores time. Then one SPRT.

Follow-ons, each its own SPRT and each gated on the previous H1: late move pruning (skip remaining quiets at depth <= 6 to 8 once a count threshold indexed by improving is passed), history in the LMR reduction, then counter-move and one-ply continuation history. I would not test LMP on the current table. It prunes by position in the move list, and the list is currently ordered by a signal that mixes both colours.

Risks. Keeping a `Searcher` alive changes object lifetime in the UCI worker, which was reworked in #268 and #284. The change should keep one bestmove per `go` and the helper-thread join order exactly as they are. Lazy SMP helpers need their own tables.

Acceptance. H1 at [0, 5] for the rebuild. The follow-ons only start after it.

### 3.4 Time management: stop throwing the last iteration away

Current implementation. The soft limit is checked only between iterations (`Searcher.java:567`, `:762`). The hard limit is `min(remaining/3, 2*soft) - overhead` (`TimeManager.java:115`). When the hard limit fires mid-iteration, `searchRoot` returns its partial best with `aborted = true`, and `iterativeDeepening` keeps the previous depth's move unless no depth has completed at all (`:686-693`).

Limitation. An iteration that starts just under the soft limit runs until it finishes or hits the hard limit, and in the second case everything it found is dropped. The iterations that overrun are disproportionately the ones where the root failed low or the best move changed, so the engine plays the move it has just refuted. Under a simple model (iteration cost growing by a factor b, start time uniform between soft/b and soft) the last iteration is cut for roughly one move in five at b = 2 and close to one in two at b = 2.5. That estimate is a hypothesis and has not been measured.

Proposal, in order of safety:

1. Accept the aborted iteration's best move only when its score is exact. A partial root result carries bound semantics: under an aspiration window a fail-high is a lower bound and a fail-low an upper bound, non-first root moves are searched with a null window and return bounds, a window re-search may be pending, and mate or tablebase scores are bounds in their own right. So require the first root move to have completed with an exact score, and accept a different move only when it was searched with a window containing its score and that score is above the first move's, outside the mate and tablebase range. Anything else is discarded as it is today.
2. Do not start an iteration when elapsed time is already past about 55% of the soft limit.
3. Extend the soft limit on a root fail-low, which the current stability scale cannot see because it only updates after a completed depth (`:737-758`).

Minimal experiment. Measure first, with no games: run `go wtime 5000 winc 50` style searches over a few hundred positions from existing PGNs and log, per search, whether the last started iteration completed and what share of elapsed time it consumed. If fewer than about 10% of searches lose their last iteration, drop this item. Otherwise SPRT step 1 alone, then step 2.

Risks. Earlier time-management results here were inflated by time forfeits on the baseline side (Phase 9B, Phase 12, and #260 changed the divisor input as well). The SPRT must report forfeits per side and be void if they differ. The 30 ms move overhead is 19% of the first-move budget at 5+0.05, which is worth knowing when reading any result at this time control.

Acceptance. H1 at [0, 5] with equal forfeit counts.

### 3.5 Quiescence ordering and table use

Current implementation. Stage 1 generates captures by bishops, rooks, queens, knights and king in that fixed order (`MovesGenerator.generateNonPawnCaptures`, `MovesGenerator.java:655`), filters by SEE >= 0 and searches them unsorted. Captures by pawns are appended and searched only if stage 1 did not cut (`Searcher.java:2072-2131`). There is no table probe or store, and the search returns a static eval after 6 plies regardless of what is hanging (`:1958`).

Limitation. A pawn capturing a piece is usually the best capture on the board and it is tried last. A queen capturing a pawn is tried before a knight capturing a queen. The comment at `:2023-2025` justifies deferring pawn captures as a move-generation saving, but that saving is paid for in subtrees. Quiescence is also re-searched from scratch every time a position recurs.

Proposal. Sort the SEE-filtered captures by victim value then attacker value, pawn captures included. As a second, separate change, probe the table at quiescence entry for a cutoff and a move, and store on exit at depth 0.

Minimal experiment. Bench q-node and total node counts at depth 13 for the sort alone. That is a useful sanity check here because sorting cannot change which positions are evaluated as leaves, only how many are visited. It is reported, not a gate. Then one SPRT for the sort and one for the table use.

Risks. Table use in quiescence raises write pressure on a 16 MB single-slot table. The #290 result shows that table policy changes can be neutral at this time control, so this half may also come back flat.

Acceptance. H1 at [0, 5] each.

### 3.6 Smaller search items

Correction history. The update at `:1538-1540` adds `error * weight` to the entry and clamps. There is no decay toward the new observation, so the entry does not converge on the mean error. At depth 16 or more a 32 cp error saturates it in one visit, and at depth 4 a 130 cp error does (issue #267 gives the same arithmetic). It updates on every bound type and on capture best moves, and it is rebuilt every move. Its merge rests on a 20-game H1. The discriminating test is three arms against each other: removed, current, and a moving average with the standard bound conditions and the table persisted. If removed is not worse than current, the current one should go regardless of the third arm.

Null move. Not running it in PV nodes and using a depth and eval scaled reduction are both standard. I rank it below RFP because RFP takes over much of the same shallow work, and the two should not be tested at once.

Fifty-move guard. `fiftyMoveSensitive` (`:1901-1903`) refuses to store or trust any entry where `clock + depth + 16 >= 100`. At a halfmove clock of 70 that is every node of depth 14 or more, and at 80 it is every node of depth 4 or more, including its move for ordering. Obsidian handles the same problem by mixing a halfmove-clock key into the hash, which keeps the table usable. I have no measurement of how often Vex's games sit at a clock above 60 in positions that are still winnable, so this is a hypothesis and a counting exercise on existing PGNs before it is anything else.

Throughput. #271 (a clock read on every node in timed games, and `makeMove` before the pruning tests) is invisible to the bench and directly visible in games. It is worth doing before the pruning work mainly because RFP and LMP change how many moves reach `makeMove`.

Re-tuning the Phase 13 constants. Aspiration delta, LMR divisor, singular margin and null-move threshold were all set on runs that cannot support them. They are best retuned together after the structural items, not one SPRT at a time now.

## 4. Classical evaluation and Texel tuning

### 4.1 Why the validation gain does not transfer

Verified method. The tuner fits 57 scalars with PSTs frozen, by MSE on game result through `1/(1+10^(-K*eval/400))`, on `data/quiet-labeled.epd` (725,000 positions with results, 703,755 after filters, doubled by colour flip). The split is by position because the file carries no game ids. Tuner and engine static evals now agree exactly.

Verified numbers. In-corpus validation MSE went from 0.05771230 to 0.05684006. On 126,510 positions from 12,048 Vex self-play games, both tuned sets are worse than their untuned base at frozen K and at refit K (A 0.13160703 against C 0.13255906, B 0.13180937 against D 0.13260478 at frozen K).

The corpus mismatch is a supported contributor. Measured on the two corpora:

| Property | Tuning corpus | Vex games |
|---|---|---|
| Positions with 15 or fewer pieces | 57% | 18% |
| Outcome variance explained by the eval | about 68% | about 20% |
| Logit per pawn at 24 or more pieces | 0.784 | 0.432 |
| Implied side-to-move bonus | +11.9 cp | +1.8 cp |

The tuning objective is dominated by calibrating how won an already decided endgame is. Vex's games are decided in balanced middlegames where that corpus has little mass. The scalars that moved most are the side-to-move and threat terms (`TEMPO` 17 to 30, `HANGING_PENALTY` 40 to 26, `PIECE_ATTACKED_BY_PAWN_MG` -20 to -32), fitted on quiet leaves and then applied by the engine at non-quiet nodes. Tuning 706 parameters landed within 0.00004 of the 57-scalar result, so the corpus has nothing more to give this feature set.

What is ruled out by the records: split leakage (no train to validation gap with 57 parameters on 1.1M positions), a global scale change (material moved at most 5 cp, K essentially unchanged) and tuner non-linearity (parity is exact).

What remains a hypothesis: search interaction. On one pinned position aspiration costs C and D about 1.8 times the nodes it costs A, which fits a larger tempo swing against a 25 cp window, and the activated backward-pawn weight removes a #277 fast path. Neither is established beyond that position.

On the screens. B, C and D are each indistinguishable from zero and from each other (pairwise SE about 20 Elo). The 2,000-game extension of D has an SE near 6.5 Elo, so it confirms D only if the true effect is around 13 Elo or more. A null there does not separate "D is neutral" from "D is +5".

### 4.2 Recommended experiment: parameter triage on Vex data, zero games

Proposal. Using the existing `--verify-production-eval` path and `EvalParams.loadOverrides`, take D's parameters and revert only `TEMPO`, `HANGING_PENALTY` and `PIECE_ATTACKED_BY_PAWN_MG` to A's values. Score refit-K MSE on the #337 holdout with a bootstrap clustered by game, which means regenerating the holdout with game ids. Then revert each changed scalar singly and rank them. Confirm on the untouched #296 (10,758 games) and #315 (3,114 games) PGNs.

Acceptance. The three-scalar reversion recovers at least two thirds of the D minus B gap with a clustered interval that excludes zero.

Falsifier. Recovery under one third. Then the loss is spread over the structural scalars and triage is pointless.

What it gates. Either outcome points to the same next step, an own-game corpus. Roughly 48,000 self-play games already exist as PGN with per-move scores (#337, #296, #315, #290, #262 and Stage 6). Sampled by game with a game-grouped split, they give a corpus on the right distribution at no game cost, with the option of blending result and search score. A match is justified only for a candidate that is at least neutral on two Vex holdouts, and at no fewer than 2,000 games.

### 4.3 Feature gaps

Against Ethereal's `evaluate.c` the absent terms that most engines keep are: passed-pawn king distance and safe-advance terms, endgame scale factors (opposite-coloured bishops, lone minor), safe checks and shelter by file in king safety, and piece-on-piece threats. The repo has direct evidence for the first (a pawn move that changed Vex's eval by 46 cp and Stockfish's by 295 with the passed term unchanged, `dev-entries/phase-22.md:256`) and indirect evidence for the second (the #262 audit found resign adjudications in dead-drawn material such as KNN against K, which means the eval reports 400 cp there). None of these should be added before the own-game corpus exists, because each needs fitted weights and the current corpus would fit them to the wrong distribution. The hand-set scale factors are the exception.

## 5. NNUE

### 5.1 What the existing evidence covers

Verified. The architecture is (768 -> 256) x 2 -> 1 with CReLU, QA 127, QB 64, scale 400, a copy-per-ply accumulator and vectorized inference. Java and Python agree on 417 of 417 positions. This is the same shape as the standard minimal recipe and nothing in it prevents a competitive first network.

Verified. Every one of the 11 screened networks was trained on at most about 43k positions, and every one used Stage 1 labels that were White-relative where the trainer expected mover-relative, which inverts the sign on roughly 24% of the corpus. The best scored 3-56-1. The supervision experiments P1 through P5, E-15, E-16 and M1 all ran on that corpus and were judged by correlation against a held-out set with the same defect, never by play. Their conclusions carry no information about strength, including the "K is exhausted" and "WDL does not help" verdicts.

Three gaps against the bullet `simple` example and nnue-pytorch, in the order I think they matter:

1. Data. 36k to 100k positions for 197k parameters. The reference recipe makes about 4 billion sample visits over hundreds of millions of positions, and the PRD's own plan was 50 to 100M. This is three to four orders of magnitude short.
2. Loss scale. The trainer passes prediction and target through `1/(1+10^(-K*s/400))` with K = 2.773456, which is a logistic scale of about 62.6 cp. The references use about 400. The gradient is close to zero beyond roughly 250 cp, so the network cannot learn the difference between a piece up and a queen up. The recorded outputs are a third of Classical's magnitude in games, and every search margin is in centipawns.
3. No position filtering and no outcome term. Both are secondary until the first two are fixed.

### 5.2 Recommended experiment: corrected-label ladder crossed with loss scale

Proposal. `trainer/scripts/acquire_stage1_lichess.py` already converts to mover-relative labels. Raise its target count to build 100k (already on disk), 1M and 5M position sets, and sample across the source file by stride instead of taking the first N lines, since the file's ordering is not documented. Train six arms, three sizes by two scales (K = 2.773 and K = 0.434, the latter equal to scale 400), plus the historical 36k recipe on repaired labels as a control. Everything else stays fixed, including passes over the data.

Cost. From the recorded 28k samples per second on CPU, about 5 minutes per 1M arm and 24 minutes per 5M arm, around an hour in total. Holding 5M records in the current Python-list loader against 15 GB of RAM is unmeasured, so fall back to 2M if it does not fit. The existing Stage 1 screen is 60 games per network, about 420 games.

Acceptance. The direction of score against Classical agrees with data size in at least one K column within sampling error (at 60 games a net's score has a standard error near 0.04, so noisy screens need not be strictly monotone, and the comparison uses pair-level scores with intervals), the clean-holdout correlation, which is the low-noise signal, trends with data size, and at least one arm reaches the existing 0.10 cutoff and goes to Stage 2. With fixed passes over the data the ladder scales data and training compute together. It does not isolate dataset size.

Falsifier for "the pipeline is now sound". The 5M arms at both scales still score like the 36k inverted networks while their correlation on clean held-out labels is high. That would point at a remaining defect or a search interaction, and the next discriminator is a fixed-node match to separate eval quality from speed.

If the ladder is monotone but short. Label all 725k quiet positions with Stockfish (about 3 hours on one thread at the recorded 66 positions per second) for an outcome-blend arm, move the loader to binary shards, and reopen the question of training on the GPU that is now available.

Risk. Stage 1 at 60 games can only see large differences. That is fine for a ladder whose question is whether the slope exists.

## 6. What not to retry

- Depth-preferred or bucketed TT replacement at 16 MB and 5+0.05 (#290, rejected with a standing note against further replacement-policy tests).
- Quiet checks in quiescence as implemented in Phase 13 (reverted for an 11% NPS loss, never strength-tested, so reopen only with a design that does not cost that much).
- LMR from the fourth move instead of the fifth, futility margin 125 or 175, contempt 50, aspiration 75. All are weak evidence, but none is worth rig time before the structural items change the tree they apply to.
- Further optimizer or parameter-set variations of Texel tuning on `quiet-labeled.epd`.
- Any further screening of the 11 historical networks, or new objective experiments judged by correlation.
- Lazy SMP strength work. Threads=1 is the only qualified configuration.

## 7. Ranked roadmap

Ranked by expected value given confidence, cost and what each unblocks.

| Rank | Experiment | Domain | Cost | Confidence that the effect is real | Depends on |
|---|---|---|---|---|---|
| 1 | Corrected-label data ladder by loss scale | NNUE | about 1 h CPU, about 420 games | high that it is informative, unknown whether any arm reaches Classical | nothing |
| 2 | Reverse futility pruning | Search | a few lines, one SPRT | high | nothing |
| 3 | Persistent side-aware history with malus, then LMP and history LMR | Search | moderate code, one SPRT then up to three more | high for the rebuild, moderate for each follow-on | follow-ons depend on the rebuild |
| 4 | Use aborted-iteration results and stop before unfinishable iterations | Search | measurement with no games, then one or two SPRTs | moderate, decided by the measurement | nothing |
| 5 | Scalar triage on Vex holdouts, gating an own-game corpus | Classical eval | no games | high that it settles the mechanism, low that it yields Elo directly | holdout regenerated with game ids |

The NNUE ladder is first because its cost is negligible and its result decides whether the largest long-term lever is open or still broken. RFP is second because it is the most established missing technique with the smallest change. The history rebuild is third only because it is more code. It has more downstream value than RFP. Quiescence ordering (section 3.5) and the correction-history three-arm test (section 3.6) are the next two.

Independence. Items 1, 2, 3, 4 and 5 have no logical dependency on one another. Items 2, 3 and 4 all edit `Searcher.java`, so they can be developed on separate branches and tested in any order, but each SPRT needs the then-current baseline. Items 1 and 5 touch only the trainer and the tuner. The practical constraint is the machine: timed matches and CPU training on the same host perturb each other, so the zero-game work (item 5, the item 4 measurement, the bench pre-checks and the item 1 training) should run when no match is in progress. None of the five reads or writes the parameters under test in the D extension. The RFP margin is the one place where a later eval change could matter, as noted in section 3.2.

One thing outside the five that would raise the value of all of them: a small fixed gauntlet against two or three external engines, run once per merged batch. Self-play alone cannot tell a real gain from a change that only exploits the previous version, and pruning changes are the classic case.

## 7a. Errata (2026-12-02, after review)

- Section 4.1 and the short version: the corpus mismatch is a supported contributor to the Classical tuning result, not a proven sole cause. Search interaction stays an open competing explanation.
- Sections 2, 3.3 and 3.5: a fixed-depth node reduction is a sanity signal for pure ordering changes, not a universal correctness requirement and not a gate.
- Section 5.2: noisy 60-game NNUE screening results need not be strictly monotone in data size. Fixed passes scale data and training compute together, so the ladder does not isolate dataset size.
- Section 3.4: a partial root result from an aborted iteration is only usable when its score is exact under the bound semantics of the window it was searched with.
- Section 3.4, amended 2026-12-26 (#356): one bound may now select the move. A root move that failed high in a finished pass of the cut iteration, and was not searched to the end again, may be played, marked as a lower bound. Everything else in the two lines above stands. The limits are in the entry "#356 is amended" of 2026-12-26 in [dev-entries/misc.md](../../../dev-entries/misc.md).
- Section 3.2: terminal handling must include stalemate, which no earlier check covers.
- Section 2: the "no decision under 2,000 games" restriction is dropped in favour of the established SPRT stopping rules.
- Header: the reference branch `phase/22-classical-screen` is local only. The "about 48,000" game figure in section 4.2 was an estimate. A PGN inventory on 2026-12-02 counted about 55,800 current-era Classical self-play games by result tag, before any duplicate removal.
- Branch note: candidates are cut from `origin/develop` on descriptive branches under the current CLAUDE.md naming, not on the phase branch.

## 8. Sources

- Ethereal `search.c`, `search.h`, `history.c`, `timeman.c`, `evaluate.c`, `tuner.h`: https://github.com/AndyGrant/Ethereal/tree/master/src
- Obsidian `search.cpp`: https://github.com/gab8192/Obsidian/blob/main/src/search.cpp
- Berserk `search.c`: https://github.com/jhonnold/berserk/blob/main/src/search.c
- Stockfish `search.cpp`: https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp
- bullet `examples/simple.rs` and docs: https://github.com/jw1912/bullet
- nnue-pytorch `docs/nnue.md`: https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md
- Lichess evaluation database: https://database.lichess.org/
- Texel's tuning method: https://www.chessprogramming.org/Texel%27s_Tuning_Method
- Internal: `dev-entries/phase-13.md`, `phase-14.md`, `phase-21.md`, `phase-22.md`, `docs/architecture/research/phase21-direction-and-preregistration.md`, `docs/engineering/investigations/2026-11-27-nnue-strength-assessment.md`, issues #266, #267, #271, #287.
