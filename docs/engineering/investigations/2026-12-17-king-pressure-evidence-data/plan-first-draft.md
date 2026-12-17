# King Pressure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** proposed on 2026-12-17, not approved. Nothing is implemented and no match is authorized.

**Goal:** Find out with one small evaluation term, and at most one SPRT, whether counting coordinated pressure on the king makes Vex stronger.

**Architecture:** The mobility pass of `Evaluator` already has every attack bitboard that is needed. It gets two more counters per side. A pure function in `KingSafety` turns them into a middlegame bonus for the attacker, and the tuner calls the same function. The existing attacker table and its weights stay as they are.

**Tech Stack:** Java 21, JUnit 5, Maven, the existing native match tools.

**Spec:** `docs/engineering/investigations/2026-12-17-king-pressure-evidence.md`

## Global Constraints

- This is a strength candidate. It fixes no defect, and it is not merged without a strength result.
- The weights are frozen before any test: 12 per attacker beyond the first while the attacker has a queen, 5 per hit on a square beside the king, 3 per attacked square beside the king that only the king defends. They are about 70 percent of the fitted values. They are not tuned, before or after the match, and get no override key.
- Middlegame score only. No allocation in the evaluation path. The evaluation stays mirror symmetric and core and tuner stay equal.
- Out of scope: safe checks, pawn storms, the king tables, `ATK_WEIGHT_*`, `SAFETY_TABLE`, any pruning rule, any refit.
- Branch `feat/king-pressure` from develop. No commit to develop, no push and no match without the owner's approval of that step.

## Review Focus

- A pinned or blocked attacker still counts, as in the existing zone count. No change is intended.
- Queens traded: the attacker count drops out and ring hits stay. Pinned by a test in Task 1.
- Bare kings and king and pawn endings: the term is 0 at phase 0. Pinned by a test in Task 1.
- Sacrificial mates near the king: reverse futility could cut more often when the attacker's score rises. Covered by the mate suites in Task 2.
- King on the board edge: the ring has fewer squares and must not wrap. Covered by the corner position in Task 1.

## Stopping rules

Each gate stops the work for good. No weight is changed to pass one.

| Gate | Continue only if |
|---|---|
| Correctness | All suites pass. Changed search pins are allowed only where the move keeps its outcome. A lost mate or a longer cold mate stops the work |
| Offline veto | At depth 8 on the 41,045 labelled positions, the error change against develop has its whole 95 percent interval below zero |
| Speed | The native paired time ratio does not fail (at most 1.05) |
| SPRT [0, 5] at 5+0.05 | H1 is accepted. H0 or the cap of 10,000 games ends the candidate as a null result |
| 400 games at 60+0.6 | Score of at least 50.0 percent |

The offline veto can only reject. A pass is not evidence of strength, because the drawish scaling candidate (#469) passes the same measure and gained nothing.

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
- Modify: tests with pinned search results, only under the correctness rule above
- Modify: `docs/engineering/investigations/2026-12-17-king-pressure-evidence.md` (results)

- [ ] **Step 1: Offline veto, first, because it is the cheapest reason to stop.** Add the candidate commit as one line to `build.sh` of the study, search all labelled positions at depth 8 with it and with its base (the pattern of `ctl8.sh`), and compare them with `controls8.py`. About 15 minutes.
Expected to continue: interval wholly below zero.

- [ ] **Step 2: Full verification**

Run: `mvn -B clean verify`
Expected: 0 failures, after each moved pin is checked with a depth probe on both builds and listed with its old and new value.

- [ ] **Step 3: Bench and native time to depth** with `tools/native-bench-pairs.ps1` and `tools/bench_gate.py`, 7 rounds, `-MinFreeMiB 4096`.
Expected: the verdict is not FAIL.

- [ ] **Step 4: One independent read-only review** of the diff with the gate results. Resolve confirmed findings. Report the gates to the owner and stop for match approval.

### Task 3: One strength decision (separate approval)

- [ ] **Step 1: Register on the PR before the first game:** commit, both jar hashes, seed 20261240 (check that it is unused), the rule table above.

- [ ] **Step 2: SPRT on native Windows**

```powershell
tools\sprt.ps1 -New <candidate.jar> -Old <develop.jar> -Tag king-pressure -Elo0 0 -Elo1 5 -TC 5+0.05 -Concurrency 6 -EngineThreads 1 -MaxGames 10000 -StrictInputs -OpeningsFile tools\8moves_v3.epd -Seed 20261240
```

The option lists (Hash 16, Classical) and the resign and draw rules are those of the accepted #475 run, and are checked in the argument manifest before launch. At the recorded rates the cap takes about 6.5 hours.

- [ ] **Step 3: Only on H1,** 400 games at 60+0.6 under the same settings, about 3.3 hours.

- [ ] **Step 4: Record the outcome** in `dev-entries/misc.md`. A pass goes to the owner for the merge decision. Anything else is closed, tagged under `archive/` and not retuned.

## Execution record

- **Approved revision and approval reference:** none yet
- **Slice progress and verification evidence:** none, nothing started
- **Outstanding work and next action:** owner decision on this plan and on the test seams of Task 1
- **Integrated verification and final review status:** pending
