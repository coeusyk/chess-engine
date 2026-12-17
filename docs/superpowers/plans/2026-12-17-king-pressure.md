# King Pressure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** approved by the owner on 2026-12-17 for implementation, local commits and the three gates before any game, with the requirements that this revision adds. Pushing, merging and every match need a separate approval.

**Disposition:** closed on 2026-12-17, candidate rejected. Gate 1 failed, and gates 2 to 5 were not run. The gates and rules below are the text committed in `dfefe7b4` before the candidate was built, and they are kept as they were. Later edits are limited to this paragraph, the execution record and one sentence about the old tuning runs. The 60+0.6 screen applies to this candidate only and is not a project rule. The code is kept under the tag `archive/king-pressure-rejected`.

**Goal:** Find out with one small evaluation term, and at most one SPRT, whether counting coordinated pressure on the king makes Vex stronger.

**Architecture:** The mobility pass of `Evaluator` already has every attack bitboard that is needed. It gets two more counters per side. A pure function in `KingSafety` turns them into a middlegame bonus for the attacker, and the tuner calls the same function. The existing attacker table and its weights stay as they are.

**Tech Stack:** Java 21, JUnit 5, Maven, the existing native match tools.

**Spec:** `docs/engineering/investigations/2026-12-17-king-pressure-evidence.md`

## Global Constraints

- This is a strength candidate. It fixes no defect, and it is not merged without a strength result.
- The weights are frozen before any test: 12 per attacker beyond the first while the attacker has a queen, 5 per hit on a square beside the king, 3 per attacked square beside the king that only the king defends. They are about 70 percent of the fitted values. They are not tuned, before or after the match, and get no override key.
- Middlegame score only. No allocation in the evaluation path. The evaluation stays mirror symmetric and core and tuner stay equal.
- Out of scope: safe checks, pawn storms, the king tables, `ATK_WEIGHT_*`, `SAFETY_TABLE`, any pruning rule, any refit.
- Branch `feat/king-pressure` from develop (`bb984213`, the same engine code as `bdc77be7`), in its own worktree. No commit to develop, no push and no match without the owner's approval of that step.
- No existing assertion is edited, removed or loosened for the candidate.

## Review Focus

- A pinned or blocked attacker still counts, as in the existing zone count. No change is intended.
- Queens traded: the attacker count drops out and ring hits stay. Pinned by a test in Task 1.
- Bare kings and king and pawn endings: the term is 0 at phase 0. Pinned by a test in Task 1.
- Sacrificial mates near the king: reverse futility could cut more often when the attacker's score rises. Covered by the mate suites in Task 2.
- King on the board edge: the ring has fewer squares and must not wrap. Covered by the corner position in Task 1.

## Why the queen weight is zero

| Date | Change | Basis |
|---|---|---|
| up to 2026-04-10 | 6 | hand-set |
| 2026-04-10 (`b50dbe59`) | -1 | best single 16-game result of 300 random samples. The Phase 13 log explains it as avoiding a double count with queen mobility and the piece tables |
| 2026-04-10 (`ac809eba`) | +5 | -1 was called a sign error: a queen near the king lowered the pressure |
| 2026-04-12 (`67c6c617`) | 0 | a queen-only run of the same random search. The same day's log declares those runs invalid, because both sides used the same jar. A later audit found that the script also swapped draws and losses when it ranked the samples (`2026-12-07-tuning-result-ingestion-audit.md`) |
| 2026-12-11 (#472) | 4, not merged | 2,000 games against develop: -5.0 Elo (-16.5 to +6.4) |

So the zero has no valid test behind it. The only sizeable test of a higher value gave no gain. `ATK_WEIGHT_QUEEN` therefore stays at 0, and the queen count goes into a counter of its own. It is never added to the attack weight, which also decides whose pawn shield is discounted when the kings stand on opposite flanks.

The new term does give the queen part of that credit: 12 when she joins another attacker, and 5 for each square she attacks beside the king. That is partly the ground #472 covered without a gain, and it is a known reason why this candidate could fail.

## Overlap with existing terms

Measured on the 41,045 positions where the term can count, before implementation (`redundancy.py`):
- The attacker table has a correlation of 0.54 with the new term. Pawn shield has 0.21, open files -0.18, and the mobility of each piece type between 0.03 and 0.15.
- All of these together explain 51 percent of the term's variance: 31 percent of the extra attackers, 43 percent of the ring hits and 20 percent of the weak squares. About half of the term is new information.
- The overlap with the table is intended in direction and not in size. A rook or knight beside the king is paid by both. After a refit of the existing terms the trio still lowered the error by 95 of its 188 millionths at depth 8, so about half of the gain could also come from other weights.
- The table is capped at 160 cp and the new term is not part of that cap. Together they reach 224 cp untapered in these positions (99th percentile 114, against 96 for the table alone).

Nothing is removed or rescaled to make room, because changing existing terms is out of scope.

## Stopping rules

The first failed gate stops the work for good. No weight is changed, no count is replaced and no gate is repeated with other settings. The full definitions, samples and hashes are in step 9 of `RULES.md`, written before any candidate build existed.

| Gate | Continue only if |
|---|---|
| 1. Correctness | `mvn clean verify` passes with every existing assertion unchanged, the three counts equal the study's counts on all 41,045 positions, and there is no net loss of mates on 3,000 mate positions at depth 10 (sign test below 0.05, or more than 30 positions) |
| 2. Offline error | On 60,000 independent Lichess positions at depth 8 the error falls by at least 0.5 percent and the 95 percent interval lies wholly below zero. The 41,045 positions are exploratory and can only reject |
| 3. Speed | The native paired time ratio does not fail (at most 1.05) |
| 4. SPRT [0, 5] at 5+0.05, separate approval | H1 is accepted. H0 or the cap of 10,000 games ends the candidate as a null result |
| 5. 400 games at 60+0.6, separate approval | The harm screen below passes |

**If an existing assertion fails,** gate 1 has not passed and the work stops. Both builds are then probed deeper on that position, so that the report can say which case it is. It is a degradation if the candidate loses a mate, a win or a draw that develop holds at the deeper probe. It is a harmless change of order if both moves keep the same outcome there. An unclear case counts as a degradation. A harmless case goes to the owner as a question, with the assertion left as it is.

**The screen at 60+0.6.** A score of 50 percent over 400 games says little on its own, so that rule is withdrawn. The match is a screen for harm at a longer time control and cannot confirm a gain.
- Material degradation means a loss of 20 Elo or more at 60+0.6. A loss of that size would show that the gain at the short time control does not carry over.
- The estimate uses game pairs. The accepted #475 match of the same size had a standard error of about 11.5 Elo, so the one-sided 95 percent margin is about 19 Elo.
- Pass: the one-sided 95 percent lower bound is above -20 Elo, which needs an estimate of about -1 Elo or better. Harm: the one-sided upper bound is below 0, about -19 Elo or worse. Anything between is unresolved. It does not pass, and it goes to the owner without extra games.
- Limits: a candidate that truly loses 20 Elo passes about 5 times in 100. One that is truly equal passes only about 54 times in 100, one that gains 10 Elo about 83 times. Losses below 20 Elo can go unnoticed. The budget stays at 400 games.

A pass of gate 2 is not evidence of strength, because the drawish scaling candidate (#469) passes the same kind of measure and gained nothing.

---

### Task 1: The term in core and tuner

**Files:**
- Modify: `engine-core/src/main/java/coeusyk/game/chess/core/eval/KingSafety.java`
- Modify: `engine-core/src/main/java/coeusyk/game/chess/core/eval/Evaluator.java` (`evaluate`, `explainEval`, `computeMobilityAndAttack`)
- Modify: `engine-tuner/src/main/java/coeusyk/game/chess/tuner/TunerEvaluator.java` (the integer evaluation, and the feature path as a fixed offset like mop-up)
- Test: `engine-core/src/test/java/coeusyk/game/chess/core/eval/KingPressureTest.java` (new), `engine-tuner/src/test/java/coeusyk/game/chess/tuner/CoreTunerParityTest.java`

**Interfaces:**
- Produces: `public static int KingSafety.pressure(int attackers, boolean queen, int ringHits, int weakRing)`, the middlegame bonus in centipawns for the attacking side.
- `attackers`: knights, bishops, rooks and queens that attack the existing king zone. `ringHits`: for those pieces, the attacked squares of `KING_ATTACKS[king]`, summed over the pieces. `weakRing`: squares of `KING_ATTACKS[king]` attacked by any piece, pawn or king of the attacker and defended by no piece or pawn other than the king.

- [ ] **Step 1: Write the failing unit tests** in `KingPressureTest`

```java
assertEquals(0, KingSafety.pressure(0, true, 0, 0));
assertEquals(8, KingSafety.pressure(1, true, 1, 1));     // one attacker earns no coordination bonus
assertEquals(58, KingSafety.pressure(3, true, 5, 3));    // 2 * 12 + 5 * 5 + 3 * 3
assertEquals(34, KingSafety.pressure(3, false, 5, 3));   // without a queen only the squares count
```

- [ ] **Step 2: Write the failing board tests.** A package-private `int Evaluator.kingPressureMg(Board board)` returns white minus black. Expected values, counted independently by the study's feature script:

| FEN | Attackers, hits, weak | Expected |
|---|---|---:|
| `6k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1` | 0, 0, 0 | 0 |
| `6k1/5ppp/8/8/8/8/1B3PPP/6K1 w - - 0 1` | 1, 1, 1 | 8 |
| `6k1/5ppp/8/6NQ/8/8/1B3PPP/6K1 w - - 0 1` | 3, 5, 3 | 58 |
| `6k1/5ppp/5n2/6NQ/8/8/1B3PPP/6K1 w - - 0 1` | 3, 4, 1 | 47 |
| `7k/8/8/8/8/8/6Q1/K7 w - - 0 1` | 1, 2, 2 | 16 |

Each position is also checked with colours swapped (`EvaluatorTest.colorFlipFen`) and must give the negated value.

- [ ] **Step 3: Run them and see them fail**

Run: `mvn -pl engine-core test -Dtest=KingPressureTest`
Expected: compilation error, `pressure` is not defined.

- [ ] **Step 4: Implement** `pressure`, the two counters in `computeMobilityAndAttack`, and the weak squares from the attack masks `evaluate` already holds. Add white minus black to `mgScore` next to `safetyTablePenalty`, and one line to `explainEval`. The queen loop has to read its zone hit even with `ATK_WEIGHT_QUEEN` at 0.

- [ ] **Step 5: Run the core checks**

Run: `mvn -pl engine-core test -Dtest='KingPressureTest,KingSafety*Test,EvalMirrorSymmetryPropertyTest,KpkTest'`
Expected: 0 failures.

- [ ] **Step 6: Mirror it in the tuner.** First add `kingPressureMatchesTheProductionEvaluator` to `CoreTunerParityTest`, using the existing `assertParity` on the five positions and their colour swaps. Run it and see it fail, then add the term to `TunerEvaluator` through `KingSafety.pressure`.

Run: `mvn -pl engine-core,engine-tuner -am test -Dtest='CoreTunerParityTest,PositionFeaturesTest,TunerEvaluatorTest' -Dsurefire.failIfNoSpecifiedTests=false`
Expected: 0 failures.

- [ ] **Step 7: Commit** on the branch: `feat(eval): count coordinated pressure on the king`

### Task 2: Gates before any game

**Files:**
- Modify: `docs/engineering/investigations/2026-12-17-king-pressure-evidence.md` (results)

- [ ] **Step 1: Gate 1, correctness**

Run: `mvn -B clean verify`, then the comparison of the three counts with `feat.tsv`, then `gates9.sh <dir> <classpath file> mates`
Expected: 0 failures with no test edited, 0 differing counts, `VERDICT PASS`.

- [ ] **Step 2: Gate 2, offline error.** `build.sh` with the candidate commit as `cand`.

Run: `gates9.sh <dir> <classpath file> error`, and only after a pass `gates9.sh <dir> <classpath file> screening`
Expected: `VERDICT PASS`, then an interval wholly below zero. Eight processes at nice 10, announced to the other session first.

- [ ] **Step 3: Gate 3, native time to depth** with `tools/native-bench-pairs.ps1` and `tools/bench_gate.py`, 7 rounds, `-MinFreeMiB 4096`, on a quiet host.
Expected: the verdict is not FAIL.

- [ ] **Step 4: One independent read-only review by another model** of the diff with the gate results. Resolve confirmed findings. Report the gates to the owner and stop for match approval.

### Task 3: One strength decision (separate approval)

- [ ] **Step 1: Register on the PR before the first game:** commit, both jar hashes, seed 20261240 (check that it is unused), the rule table above.

- [ ] **Step 2: SPRT on native Windows**

```powershell
tools\sprt.ps1 -New <candidate.jar> -Old <develop.jar> -Tag king-pressure -Elo0 0 -Elo1 5 -TC 5+0.05 -Concurrency 6 -EngineThreads 1 -MaxGames 10000 -StrictInputs -OpeningsFile tools\8moves_v3.epd -Seed 20261240
```

The option lists (Hash 16, Classical) and the resign and draw rules are those of the accepted #475 run, and are checked in the argument manifest before launch. At the recorded rates the cap takes about 6.5 hours.

- [ ] **Step 3: Only on H1,** 400 games at 60+0.6 under the same settings, about 3.3 hours, judged by the harm screen above.

- [ ] **Step 4: Record the outcome** in `dev-entries/misc.md`. A pass goes to the owner for the merge decision. Anything else is closed, tagged under `archive/` and not retuned.

## Execution record

- **Approved revision and approval reference:** owner approval of 2026-12-17 for Tasks 1 and 2, with added requirements that this revision implements
- **Slice progress and verification evidence:** Task 1 done in `a26b6223`. Deviations: the board tests read the public `explainEval` line, so `Evaluator.kingPressureMg` was not added, and the tuner holds the term in its own field, because existing tests pin `fixedOffset` to mop-up alone. Task 2, step 1: gate 1 did not pass. Six existing assertions fail (two on mates in one ending, two exact node counts, two sweep guards), and the comparison of 3,000 mate positions was aborted by hand and is inconclusive. Steps 2 and 3 were not run
- **Outstanding work and next action:** none. The owner closed the candidate as rejected on 2026-12-17. Nothing was retuned
- **Integrated verification and final review status:** gate 1 failed. One independent review by another model is done, its confirmed findings are in the report, and it advises closing the candidate
