# Launch note: second bounded screen of the mate verification correction, with Empyrean I (#495, PR #584)

Written on 2026-12-25 before the first game. No outcome of this match was seen when this was written. The result of the first screen (Classical, 1,000 games, -11.1 Elo, standard error 8.3, threshold -13.6, PASS) was known and is the reason why the reading below is fixed in advance.

| Item | Value |
|---|---|
| Authorization | The owner authorized one 2,000-game screen with Empyrean I and a new seed on 2026-12-25 |
| Registration | `docs/engineering/investigations/2026-12-25-mate-verification.md` at `aeb8b1dd`, section "Proposed match registration". Every value there is kept except evaluator, number of games and seed |
| Condition that failed | The registration requires PASS or WARN in the time to depth gate with both evaluators. The gate gave FAIL with Empyrean I (1.061). That result stands. The owner's exception permits this competitive evaluation. It is not production acceptance |
| Kind | 2 of `strength-testing-policy.md`, bounded screen, fixed count, no stopping rule, no `-sprt` group |
| Question | Does the correction cause a large loss of strength when both sides use Empyrean I? Nothing is claimed about a gain |
| New and old | NEW is `mate-verify.jar` from `90e9bc54`, the first `-engine`. OLD is `develop-722c336a.jar`. A positive Elo means that the correction is stronger |
| Games | 2,000 (1,000 opening pairs). No extension, no second seed, no interim reading |
| Pass rule | FAIL if the Elo estimate is below -1.645 standard errors, the standard error taken from the opening pairs. From the first screen the standard error is expected near 5.9 and the threshold near -9.6. `pair_screen.py` computes it, unchanged |
| Reading | PASS: no large regression was detected. It is not proof of non-regression, neutrality or a gain. FAIL: evidence of harm at that threshold, and the change is held until the owner decides |
| Evaluator | `EvalType=NNUE`, `StrictNnue=true`, `empyrean-1.nnue` (`vex-own-1`), SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, on both sides |
| Setting | 5+0.05, concurrency 6, one thread, Hash 16, native Windows |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random, seed 20261236. The seed was searched for in all refs, in `vex-nnue-work`, in the text files of `vex-bench` and in the native checkout, and is used nowhere else |
| Hashes | NEW `850a4d87b4dda6dbdf0c8f6bd7e41a98c2701269a5c3e5b9e637993d38ba24cb`, OLD `e0ebee3c247962aec065266c8b9322dc25097408ffcf763bcf67cc95e9abc1f1`, the jars of the gate and of the first screen |
| Host | exclusive reservation, quiet host check, mean CPU at most 15 percent and at least 8,192 MiB available at the start, pressure monitor and memory record during the match |
| Prediction | near 0 Elo. The gate measured 6.1 percent more time to depth 13 on the bench positions, mostly from one position. If that were a general slowdown the time-odds slope (about 123 Elo per halving) would predict about -10 Elo. The measured exposure of game positions is far smaller |
| Void when | the validator does not report `COMPLETE_CAP`, a hash differs from the prepared record, or one side loses more than 5 games on time. The limit of 5 is not scaled up for the larger number of games |

## How the two screens are read together

Fixed before this match:

1. Each screen has its own verdict under its own rule. No verdict comes from pooled games, because the evaluators differ, and neither verdict changes the other.
2. A combined estimate over both screens may be shown as a description, with its standard error and with the words "two evaluators, not a registered test".
3. PASS here and PASS there: no large regression was detected with either evaluator. A small loss, up to roughly the thresholds, stays possible with both and is stated as such, with the 95 percent intervals.
4. FAIL here: evidence of harm with the optional evaluator. The recommendation is then to hold the merge.
5. Whether the correction is merged is the owner's decision in every case.
