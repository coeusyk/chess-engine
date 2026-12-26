# Launch note: bounded screen of the mate verification correction (#495, PR #584)

Written on 2026-12-25 before the first game. No outcome was seen when this was written.

| Item | Value |
|---|---|
| Registration | `docs/engineering/investigations/2026-12-25-mate-verification.md` at `aeb8b1dd`, section "Proposed match registration". Every value there is kept except the condition named below |
| Changed condition | The registration requires PASS or WARN in the time to depth gate with both evaluators. The gate gave PASS with Classical (1.012) and FAIL with Empyrean I (1.061). The owner granted an explicit exception on 2026-12-25 for competitive evaluation. The exception is not production acceptance, and the FAIL stays on record |
| Kind | 2, bounded screen, fixed count, no stopping rule, no `-sprt` group |
| New and old | NEW is `mate-verify.jar` from `90e9bc54`, the first `-engine`. OLD is `develop-722c336a.jar`. A positive Elo means that the correction is stronger |
| Games | 1,000 (500 opening pairs). No extension, no second seed |
| Pass rule | FAIL if the Elo estimate is below -1.645 standard errors, the standard error taken from the opening pairs, about -15 Elo. `pair_screen.py` computes it |
| Reading | PASS: no large regression was detected. It is not proof of non-regression, neutrality or a gain. FAIL: evidence of harm at that threshold |
| Evaluator | Classical on both sides. The match does not establish anything about Empyrean I |
| Setting | 5+0.05, concurrency 6, one thread, Hash 16, native Windows |
| Openings | `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, random, seed 20261235. The seed was searched for in all refs, the untracked run folders, `vex-bench` and the native checkout and is used nowhere else |
| Hashes | NEW `850a4d87b4dda6dbdf0c8f6bd7e41a98c2701269a5c3e5b9e637993d38ba24cb`, OLD `e0ebee3c247962aec065266c8b9322dc25097408ffcf763bcf67cc95e9abc1f1`, the jars of the gate |
| Host | exclusive reservation, quiet host check, mean CPU at most 15 percent and at least 8,192 MiB available at the start, pressure monitor during the match |
| Prediction | near 0 Elo. The bench tree changes in 4 of 31 positions with Classical |
| Void when | the validator does not report `COMPLETE_CAP`, a hash differs from the prepared record, or one side loses more than 5 games on time |
