# Empyrean I external matches against chess22k 1.14 and Carballo 1.8: frozen decision record

Frozen on 2026-12-20 before the first game of either match. The matches are registered in step 5 of
`docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md`. The owner's batch of 2026-12-20 authorizes them as
informational external strength measurements on the frozen integrated V8 candidate. They do not waive production
qualification. They are run under revision 6 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`.

## Candidate

- Commit `e5db07c7289506002ce59486c43006277ab71f1d` on `fix/empyrean-output-layer-v8`: candidate C (`0a1abb9d`, the reliability and packaging commits) plus the V8 output layer (`e178d26f`) and its review fix (`e5db07c7`). No rejected experiment or diagnostic switch is in its ancestry.
- Jar `assets/vex-v8-e5db07c7-bundled.jar`, SHA-256 `aa49aa650b5d753ad3b372685d6fc31da8f99ffc885f5dec90ed0eab6eda0c71`. This is the same file the internal match played. Empyrean I is bundled: network SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, stored name `vex-own-1`.
- Built with `mvn -pl engine-core,engine-uci -am package -DskipTests -Dvex.networkDir=DIR`, where DIR holds `empyrean-1.nnue`.
- Vex options: Hash 64, Threads 1, EvalType NNUE, StrictNnue true, OwnBook false, SyzygyOnline false. EvalFile is left empty, so the bundled network loads. This is the profile `empyrean-1-v8` in `tools/external-engines.json` at `b0873add`.

## Conditions, the historical ones

- chess22k 1.14 and Carballo 1.8 have the same pinned artifacts and options as in Phase 23 (`tools/external-engines.json`, unchanged for them).
- 10+0.1, one thread per engine, Hash 64, concurrency 6, no adjudication, `-repeat -recover`.
- 100 games each, as 50 colour-reversed pairs.
- Openings: `noob_3moves.epd` (SHA-256 `2011193b...a603347`) in random order with `plies=4`. The seeds are 176428391 for chess22k and 208731649 for Carballo, the baselines' seeds.
- Cute Chess 1.5.1. Java is the same Zulu 21 installation (version line `21.0.10`) as the baselines.
- Launcher: `tools/external_match.py` from the local branch `infra/match-identity-preflight` at `b0873add`. It is in `bin/` unchanged, together with the tools it loads. `bin/handshake.py` belongs to this folder only. `bin/run_with_monitor.py` is the repository's copy.

## Order, gates and stops

- chess22k runs first, then Carballo, one at a time and never beside any other match or benchmark.
- `launch.sh ENGINE SEED` refuses to start if any of these fails:
  - `FROZEN.sha256` must verify.
  - No other engine or Java process may be running.
  - Prepare-only must pass. The launcher refuses when the evaluator check could not replay the match's own settings.
  - A UCI handshake of every engine, started exactly as the manifest starts it. The Vex side must print Empyrean I's SHA-256.
  - The host preflight: mean CPU at most 15 percent over 30 one-second samples and at least 8,192 MiB free.
- The pressure monitor records during play.
- Hard stop for a hung host or the session deadline only: 1 hour after the first game, or at 10:17 AM IST on 2026-12-20, whichever is first. A stopped run is void.
- A match does not start unless it can finish before the hard stop at its expected length (about 10 minutes).

## Rules, copied from step 5

**External rule.** The purpose is to measure progress, not to beat either engine. For every opening the pair score of Empyrean I is compared with the pair score of Classical in the baseline with the same seed. Over the 100 pairs of both opponents the mean difference, with a 95 percent interval of 1.96 standard errors, has to lie above zero. Each opponent is also reported alone. If the openings do not match the baseline's, the difference is computed unpaired and that is disclosed.

**Void and stop rules.** A match is void when any of these holds:
- The evaluator check fails. The Vex side must match its own evaluator in at least 90 percent of its first-move searches and the other one in at most 20 percent.
- The games are not complete.
- More than 1 percent of the games end by time loss, crash, disconnect or illegal move.

No match is repeated or extended, and only one runs at a time.

## Analysis, fixed now

- **Per opponent:**
  - Use `audit()` of `tools/external_assessment.py`, the method of the baselines: Vex W/D/L, score by colour, and the score with the pair-based 95 percent interval (1.96 standard errors of the mean pair score over 50 pairs).
  - The Elo conversion of the score and its bounds.
  - The termination classes from `tools/match_validation.py`.
- **Paired difference:**
  - For each opening (the EPD start position), Empyrean I's pair score minus Classical's pair score in the baseline PGN (`docs/engineering/investigations/2026-12-15-external-assessment-data/`), in points per game.
  - Mean and 95 percent interval (1.96 times the sample standard deviation over the square root of the number of pairs), per opponent and over both together.
  - The rule is met when the lower bound over both opponents is above zero.
  - Openings missing from either side are counted and reported. With unmatched openings the comparison is made unpaired (difference of the two scores, standard errors combined in quadrature) and disclosed.
- **Evaluator check:** `bin/evaluator_check.py` on the match's own `arguments.json`, over the first move of each of the 50 games the Vex side starts.

## Differences from the baselines, disclosed with the results

- **The jar.** The baselines played the published v0.8.1 jar with Classical. The candidate is a later build that changes more than the evaluator: razoring on the network path only where Classical scores the node, and the exact-knowledge endings scored by Classical. The comparison measures the candidate as a whole, not the network alone.
- **KPK.** Classical in the baseline lacks KPK.
- **Date and host.** The baselines ran on 2026-12-15. Host state is recorded on the day.
- **Elo estimates.** A difference of Elo point estimates is not reported as an established improvement. Only the registered paired test above is.
