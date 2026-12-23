# Launch note: `h512_s8_a` against `s512_base` (#575)

**Status: approved by the owner and played on 2026-12-23, verdict accepted.** The result is in section 14 of `docs/engineering/investigations/2026-12-22-h512-output-heads.md`. Everything below was written before the match and is unchanged. The rules are those of section 6 of the plan, frozen in `c9cb7ae6`. This note adds the identities, the prediction and the commands.

## The six items of `docs/engineering/strength-testing-policy.md`

1. **New engine.** `NEW`, the first `-engine` block, is `h512_s8_a.nnue` (H=512, SCReLU, eight outputs). `OLD` is `s512_base.nnue` (H=512, CReLU, one output). Both run on the same jar. Cute Chess prints `Score of NEW vs OLD`, so a positive Elo favors `h512_s8_a`.
2. **Test.** `-sprt elo0=0 elo1=10 alpha=0.025 beta=0.025`, LLR bounds -3.664 and +3.664. Two networks are nominated, so M = 2. This is fixed now and stays if the second match is never played.
   - H0: `h512_s8_a` is not stronger than `s512_base` (0 Elo).
   - H1: it is 10 Elo stronger.
3. **Cap.** `-games 10000`, and at most 8 hours. A match that ends at either is undecided. It is not extended, restarted or pooled.
4. **Identities,** checked in the run folder on the Windows drive when the manifest was made. The launch script and the preflight check them again.

   | File | SHA-256 |
   |---|---|
   | `engine-under-test.jar`, both sides, commit `1a8822d6` | `4d7e7a8dc9e3b5d9a26b5c7e84a66f735edeab9e217847ece4c78c54aee61dda` |
   | `h512_s8_a.nnue`, uuid `h512_s8_a` | `31adc06fe061b11d2b9bf0575ef6d7973b760fd4d9af3f7d0e7c65548bf58585` |
   | `s512_base.nnue`, uuid `s512_base` | `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07` |
   | `noob_3moves.epd`, random order, 4 plies, `-srand 2026122303` | `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347` |
   | `arguments.json` with local paths, not committed | `a9b17c645d95ecf187084fbfde8e4720781bd3bb1aa309281d75130e870fa080` |

   Options on both sides: `Threads=1`, `Hash=16`, `EvalType=NNUE`, `StrictNnue=true`. Only `EvalFile` differs. JVM: `--add-modules jdk.incubator.vector`, OpenJDK 21. Cute Chess 1.5.1.
5. **Unchanged constraints.** `tc=5+0.05`, concurrency 6, `-repeat`, `-recover`, `-resign movecount=5 score=400 twosided=true`, `-draw movenumber=40 movecount=8 score=10`. Host gate: at least 8,192 MiB free and a mean CPU of at most 15 percent. Against the manifest of stage B, only the network of `NEW`, alpha and beta, the opening seed and the paths differ.
6. **Prediction: between -10 and +30 Elo, with +10 as the middle.** This is a judgement and not a computed interval.
   - The head costs 0.8 percent of the bench time of `s512_base`, less than 1 Elo at the usual 60 per doubling. Speed therefore decides nothing here, unlike in stage B.
   - On the holdout the error of this network is 4.3 percent below that of `s512_base`. In stage B the network with 3.1 percent more holdout error scored -23.9 Elo, although it was faster. One match gives no exchange rate, and its estimate is biased by the early stop. It only suggests that the holdout points in the right direction.
   - On fresh positions this network is better by 2.5 percent (puzzles) and 1.2 percent (games). The same head with the other seed is worse by 1.2 percent on the puzzles. A part of the advantage may therefore be the seed.
   - Solved mates and kept endgame results are level with `s512_base`.
   - Expected games, simulated with independent games (`sprt_sim.txt` of #562, alpha = beta = 0.025):

   | True difference | Draw rate | Accepted | Rejected | Undecided | Mean games |
   |---:|---:|---:|---:|---:|---:|
   | -10 | 0.33 | 0.000 | 1.000 | 0.000 | 1,998 |
   | 0 | 0.33 | 0.023 | 0.855 | 0.123 | 5,289 |
   | +5 | 0.33 | 0.276 | 0.294 | 0.430 | 7,414 |
   | +10 | 0.33 | 0.858 | 0.020 | 0.122 | 5,275 |
   | +15 | 0.33 | 0.998 | 0.000 | 0.002 | 3,008 |
   | +20 | 0.33 | 1.000 | 0.000 | 0.000 | 2,007 |

   At 1,480 games an hour the mean at a true 0 or +10 is about 3.6 hours, and 10,000 games take 6.8 hours. A true gain of about 5 Elo ends undecided more often than in any other way.

## Adjudication and validity

- `adjudication_check.py` of #562, SHA-256 `b45bbc589706be93a786917e53e88877c36f3b01f930f9f01450b9a0f44a82d4`, run with `--alpha 0.025`. Every adjudicated game is judged. A verdict needs the recorded LLR at 3.664 and the corrected LLR at 2.944 in the same direction. Otherwise the match is undecided.
- `evaluator_check.py` over the whole PGN, with both network digests. Each side needs 360 verifiable searches, or 90 percent of its games when it has fewer than 400.
- The match is invalid after a crash, an illegal move, a disconnect or more than 10 losses on time, and when `quiet_host.py judge` finds more than 5 percent disturbed samples.
- `recompute_match.py` and `replay_games.py` of stage B recompute the result without the match tools.

## Reading the result

| Outcome | What may be said | What may not be said |
|---|---|---|
| +3.664 reached, corrected LLR at least +2.944 | Accepted: this network is stronger than `s512_base` at 5+0.05, one thread, Hash 16. The second match is not played | That the gain is 10 Elo, that it holds at longer time controls or with more threads, that another seed would repeat it, or that the network is ready for release |
| -3.664 reached, corrected LLR at most -2.944 | Rejected: a gain of 10 Elo over `s512_base` is rejected | That it is weaker, or that SCReLU and buckets do not help |
| A bound is reached and the corrected LLR falls short | Undecided, with both LLRs | Either verdict |
| 10,000 games or 8 hours without a bound | Undecided: no demonstrated gain | That the networks are equally strong |
| Invalid match | Nothing | Anything about strength |

After a rejection or an undecided end, the second candidate `h512_s1_a` may play with seed 2026122304 and the same bounds. It needs its own word from the owner.

## Launch

The approval names the time window and confirms that sessions of other projects are closed until the end is announced. In the folder of the run that holds `tools/`, with `VEX_LOCK`, `LEDGER`, `VEX_PWSH`, `JAVA` and `CUTECHESS` set, `RUN` as the WSL path of the run folder and `DATA` as the data folder of this experiment:

```bash
bash "$DATA/task4/match-1/run_match.sh" "$RUN" "$DATA"
bash "$DATA/task4/match-1/watch_match.sh" "$RUN"     # beside it, in the background
```

`run_match.sh` takes the exclusive reservation, looks for other work for 60 seconds, and starts the host gate, the monitor and `launch.ps1`. Status 4 means that other work was seen, and 97 that the host gate failed. In both cases nothing has started. A refused start does not use up the match, an existing log or PGN does. `launch.ps1` ends with status 2 when the jar or the opening book is not the pinned file, and refuses to play when the arguments differ from `arguments.json`. The preflight of `sprt.ps1` checks both networks against their digests.

`watch_match.sh` never prints a score. It stops the process tree of this match's own `cutechess-cli.exe`, found by its PGN path, after 8 hours or at a fault that makes the match invalid. It notes the stop only when it succeeded and tries again otherwise. Afterwards `match_validation.py` is run with `--expected-games 10000 --sprt`, and with `--stop-requested` if the match was stopped.

**Tested without a game on 2026-12-23:** the manifest was written with `-Prepare`, and both networks passed the preflight. The whole chain was run against a throwaway folder with a wrong jar and a private lock file. It passed the quiet check and the host gate and refused the jar with status 2. After the independent review two points were corrected and tested: a stop that fails is tried again until the process has ended (with a stand-in process), and a refused start does not use up the match, while an existing log does.
