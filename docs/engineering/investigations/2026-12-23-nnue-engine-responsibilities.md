# What the engine should take over from the neural evaluator

Date: 2026-12-23. An assessment after the failed production qualification of `h512_s8_a` (`2026-12-23-h512-s8a-production-qualification.md`, #577). It reads code, saved games, earlier records and tablebases. No engine was run, no code changed and nothing here is approved. Tracking: #405, #533. Scripts and their output: `2026-12-23-nnue-engine-responsibilities-data/`.

## Verdict

> **Outcome, 2026-12-23:** the measurement recommended in the first point was made and failed. Classical won 128 of 150 difficult endings (135 were required) and 11 more than `h512_s8_a` (15 were required). The wider rule is dropped. Result: section 9 of `docs/superpowers/plans/2026-12-23-four-man-endings.md`. The assessment below is unchanged.

- **Endings with four men: probably the engine's job, and cheap to find out.** Two positions point to Classical converting them where networks do not. One measurement without any code change can confirm or refute it. This is the only further work recommended now.
- **A zugzwang guard: defer.** The invalid assumption is real, but it belongs to null move and not to the network, and zugzwang is very rare where the obvious material guard would apply. Such a guard would be fitted to `mates-60`.
- **Reverse futility pruning: leave it alone.** It is wrong wherever a static score is wrong, and no safeguard is known that costs less than the rule saves.
- **Exact tablebases (#524): a feature of its own for both evaluators,** not a repair for a network. **Another training run, and progress-aware scoring: no.**
- **Check the registered gates before the next match, not after it.** This costs nothing and should be adopted whatever else is decided.
- **None of this opens the default.** Two of its requirements stay out of reach of every option here: no short mate missed at all, and at most 30.52 MiB more memory than Classical.

## What is demonstrated and what is not

| Statement | Status |
|---|---|
| With reverse futility off everywhere, `mates-60` and `mirror-4` are found. With null move off everywhere, only `mates-60` is | demonstrated |
| `mates-60` is a zugzwang and `mirror-4` is a threat | demonstrated, by a search of all replies |
| In `mates-60` the cut at the defender's first node hides the mate | demonstrated for Empyrean I (trace, and the rules off at that node alone), inferred for `h512_s8_a` |
| In `mirror-4` one particular node hides the mate | not established |
| In the two lost endings the network makes no progress | demonstrated with the tablebase, see below |
| It makes none because its score does not reward progress | **hypothesis.** Neither evaluator's static score follows the distance to the win in those games |
| Classical converts them because of its mop-up term | hypothesis, already left open on 2026-12-18 |
| Retraining cures either failure | contradicted so far, see the options below |

**Progress in the two endings** (`progress.py` in the data folder of the qualification record). The numbers are half-moves to the next capture that keeps the win, at each move of the attacker:

| | Classical | `h512_s8_a` |
|---|---|---|
| Queen against pawn | 23 falls to 1 and mates | starts at 23, stays between 21 and 33, ends at 31 |
| Queen against rook | 33 falls to 1 and mates | starts at 33, stays between 19 and 37, ends at 27 |

The static scores do not explain the difference. Over the network's own games their rank correlation with progress is +0.33 and -0.29 for Classical and -0.12 and +0.19 for the network.

## 1. Zugzwang and pruning

The two rules fail for different reasons, and only one of them has a principled safeguard.

| | Null move | Reverse futility |
|---|---|---|
| Assumption | having to move is not a disadvantage | the position is worth at least the static score minus a margin |
| Fails | in zugzwang, with any evaluator | in zugzwang, and wherever the static score is wrong by more than the margin |
| Guard today | one piece besides pawns, no check, no second pass in a row, static score at least beta, remaining depth 4 or more | the same piece guard, no check, no main line node, remaining depth 6 or less |
| Principled safeguard | verify: after a cut, search the node again at reduced depth without passing, and keep the cut only if it holds | none known. Verifying costs the search that the rule exists to save |

**Only null move would need to change for `mates-60`.** The mate is found with either rule off alone, with Empyrean I and with `h512_s8_a`. Zugzwang breaks the assumption of null move exactly, while for reverse futility it is one of many ways to be wrong.

**The obvious guard is not supported by base rates.** It would forbid both rules when the side to move has a single minor piece. The tablebases say how often moving is worse than passing in positions with 4 and 5 men from 3,049 finished games (`zugzwang_rate.py`):

| Side to move has | Different positions | Zugzwang |
|---|---|---|
| pawns only (guarded today) | 2,522 | 7 (0.28 percent) |
| one knight | 2,386 | 4 (0.17 percent) |
| one bishop | 4,998 | 0 |
| two minor pieces | 416 | 0 |
| one rook | 8,460 | 0 |
| one queen | 1,637 | 0 |

`mates-60` is a lone bishop. Such a guard would touch 7.8 percent of all moves played in those games, to catch something that occurs in 4 of 7,384 positions with a lone minor piece. This does not refute the guard for positions with more men and blocked pawns, like `mates-60` with its ten, but nothing supports it there either.

**What stays closed:** wider margins (rejected twice), a lower maximum depth (rejected), and a null-move probe before each reverse futility cut, which cannot help in a zugzwang.

**Verdict: credible in principle, not worth doing now.** Verified null move is an ordinary search candidate for both evaluators under #401 and would have to prove itself in games. It should be taken up when a candidate fails the tactical gate on a zugzwang alone. The first step would then need no code: fresh mates with a lone minor piece, searched with and without `-Dvex.off=nmp`, to see whether there is anything to gain.

## 2. Converting endings

**Why the two cases are exposed.** `NnueEvaluator.classicalOwns` gives Classical two groups: king and pawn against king, which it knows exactly, and pawnless positions with a bare king, where its mop-up term drives the king to the edge. The rule had to be closed, meaning that no capture or promotion leads out of it, and it was limited to endings Classical has special knowledge of. Queen against pawn and queen against rook have a second side with material, so they stayed with the network. This was known: the record of 2026-12-18 names both as outside the rule. No one extended it, because Empyrean I then converted both in its final build. That success was fragile: `queen-knight-pawn` failed in two of its three engine builds of 2026-12-19.

**A wider rule that is also closed exists: at most four men.** Captures and promotions never add men. It contains both lost endings.

| Option | Correctness | Generality | Cost to users | Cost to maintain | Likely value |
|---|---|---|---|---|---|
| Rule as it is today | right inside the rule | two groups | none | none | bare kings and king and pawn work |
| **Classical for all positions with at most four men** | heuristic. Classical has known errors with drawn material, and scores jump on entry | every network, 291 of 3,049 games | none | one condition and its tests | reliable conversion, **if** Classical is really better there. Unknown |
| Exact tables for up to four men | exact, for both evaluators, also where Classical fails (bishop and knight: 17 of 25) | complete within four men | 4.1 MiB beside a jar of 2.3 MiB | a decoder in Java, or a dependency, with licence and correctness work | highest reliability, largest effort |
| Local tables chosen by the user (#524) | exact | up to five men in the 940 MiB set used here | a download, so most users have none | the same decoder | does nothing for a default installation, and therefore nothing for the gate |
| Progress-aware scoring, such as damping by the fifty-move counter | heuristic | every position | none | touches the table and every score | low. The next capture is 19 to 37 half-moves away, and the searches of these games end at a median depth of 14 |
| More targeted training | not controllable | one network at a time | none | a full qualification per network | low. The endgame arm of 2026-12-20 failed its gate. All 17 networks of the direction study converted bishop and knight in 1 of 10 positions without Classical's help, and that study advised keeping today's rule or revisiting #524 |
| Nothing, keep Empyrean I | as released | as released | none | none | the baseline |

**How often it matters.** In 3,049 finished games of six matches (`pgn_endings.py`):

- 291 games (9.5 percent) reached four men outside today's rule. 25 (0.8 percent) were queen against pawn or queen against rook.
- In one of the 291 games a player gave away the tablebase result with four men left, and in 12 of all games with five or fewer. None of the 25 was given away.
- Two of the six matches adjudicated clear wins, which hides failed conversions. The other four, with 800 games, did not.

So the strength at stake is close to nothing. The value lies in not embarrassing a user who plays such an ending out, and in meeting a mandatory requirement.

## The smallest experiment

> **Approved by the owner on 2026-12-23.** The protocol is in `docs/superpowers/plans/2026-12-23-four-man-endings.md` and replaces the text below where the two differ.

**Question:** does Classical convert endings with four men better than the networks, in general and not only in two positions?

**No engine change is needed.** The set is closed, so a search that starts inside it would be exactly Classical's search if the rule were widened. Today's Classical is therefore the prediction for the changed engine, and the jar that develop builds can answer the question.

| | |
|---|---|
| Positions | 150 won ones, 25 each of queen against rook, queen against pawn on its sixth or seventh rank, rook against pawn, queen and pawn, two pawns, and bishop and pawn against a bare king. 50 drawn ones to hold, 25 each of bishop and knight against rook. Drawn at random with a new seed, checked with the tablebase |
| Arms | Classical, `h512_s8_a`, Empyrean I |
| Play | 200,000 nodes a move as in the registered simple mates. The opponent plays the longest tablebase defence |
| Tools | the engine driver of `step1.py`, python-chess and the tables already on disk. One script of about 60 lines |
| Budget | 60 minutes on WSL with at most four processes. No GPU, no match, no download |

**Rules, to be frozen before the first game:**

1. *Classical is good enough:* it keeps at least 135 of the 150 wins.
2. *Classical is better:* at least 15 more wins than `h512_s8_a`, one-sided sign test over the differing positions below 0.05, and no fewer than Empyrean I.
3. *Classical does no harm:* in no class more than 2 wins fewer than either network, and at most 1 draw fewer.

| Outcome | Consequence |
|---|---|
| All three hold | propose the wider rule, with a plan of its own: closure and unit tests, unchanged Classical bench, the registered endgames, simple mates and king-and-pawn checks, then a match against loss of strength |
| 1 fails | Classical's knowledge is not enough. The wider rule is dropped, and only exact tables would remain |
| 1 holds, 2 or 3 fails | the network is not worse in general, or the change would do harm. The direction stops |

One run, no second sample and no adjusted limit. That `h512_s8_a` would pass the two lost positions after the change is certain by construction, since both games start with four men. It must not be counted as evidence.

## 3. Order of the checks

> **Adopted by the owner on 2026-12-23.** The rule now in force is in `docs/engineering/strength-testing-policy.md`, "Network candidates: production screening before a match". The text below is the proposal.

`h512_s8_a` played a match of 1,951 games before anyone knew that it fails the registered gates. The engine checks of #575 did include mates and endgames, but they compared it with `s512_base`. A weakness that both networks share cannot show up that way. Proposed for every future candidate:

| Step | Check | Reference | Cost |
|---|---|---|---|
| 1 | offline selection | incumbent | as today |
| 2 | integer parity, accumulators | exact reference | as today |
| 3 | **tactical gate, four threads, played endgames** | **Classical** | about 40 minutes on WSL, about 30 where Classical's saved results for the same jar can be reused |
| 4 | native speed and memory session | Classical and incumbent | as today |
| 5 | match | incumbent | as today |

- **Existing tools are enough.** `stage1.sh`, `analyze_stage1.py`, `diagnose.py` and `step1.py` take the jar and the network as files. Only the pinned hashes and the file name of the network change.
- **Rule:** a candidate that fails step 3 at the optional level plays no match, unless the owner approves one as pure research with the failure on record.
- **The limits stay the registered ones.** The order changes, the requirements do not.

## Does the benefit justify more work?

| Goal | What still stands in the way | Reached by the options here? |
|---|---|---|
| A stronger optional network than Empyrean I | the endings, `mates-60`, then speed and memory, which are unmeasured | only if both the wider rule and a zugzwang safeguard succeed |
| NNUE as the default | the same, and `mirror-4`, the memory limit (Empyrean I needs 53.3 MiB more than Classical, the limit is 30.52), and matches against Classical and other engines | no |

The strength is there: Empyrean I beat Classical 164 to 22 with 14 draws, and `h512_s8_a` stands two accepted matches above it. What is missing is reliability in rare positions and a memory cost inside the limit. That speaks for one cheap measurement and against a new programme. If the measurement fails, keeping Empyrean I as the optional network is a sound end state.

## Limits

- The zugzwang rates cover positions with at most five men. Blocked positions with more men are not covered, and `mates-60` is one.
- The game figures come from matches among Vex versions and two other engines at short time controls.
- Whether a Java decoder for the tables can be taken over under GPL-3.0 was not looked into.
- Statements about how other engines verify null move are general knowledge and were not checked here.
