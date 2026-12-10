# Drawish endgame scaling: native SPRT (2026-12-10)

Records of the strength test of PR #469 (candidate `e857ba3`) against the qualified baseline `c2ea26d`. Native Windows run of `tools/sprt_linux.py` from a run folder outside the repository, approved by the owner on 2026-12-09 with bounds [0, 5], at most 10,000 games and a 7 hour hard stop. The SHA-256 of every file except this manifest is in `SHA256SUMS` (SHA-256 of that file `4256345709d2b2e7831d34eed614b9d065e7340fc46df159d1fb17a3a9080225`).

## Result

H0 accepted at the boundary (COMPLETE_BOUNDARY): 6,457 games, 3,228 complete opening pairs, 5 games in flight at the boundary, none abandoned. The candidate scored 1,836 wins, 1,909 losses and 2,712 draws (49.4 percent), -3.9 +/- 6.4 Elo, LOS 11.6 percent, LLR -2.96 against bounds -2.94 and 2.94. No game was lost on time and no illegal move was played. The first game started at 04:15:54Z and the run ended at 08:21:20Z, inside the hard stop.

| Setting | Value |
|---|---|
| NEW | `552ecf283d1632d5fcf936681915c3ef3fbb7469b1bab3ded67d1d0dc79bf672` (`e857ba3`) |
| OLD | `fd70847988407953a9d1f83bf1efd57dcd7577cbe804b6ff23a57e8eea7763ee` (`c2ea26d`) |
| Openings | `8moves_v3.epd` `1f055af431656f09ee6a09d2448e0b876125f78bb7b404fca2031c403a1541e5`, random order, seed 20261211, paired |
| Conditions | 5+0.05, one thread each (`--engine-threads 1`), concurrency 6, identical options: Hash 16, PawnHashSize 1, MultiPV 1, Contempt 0, OwnBook false, SyzygyOnline false, EvalType Classical |
| Argument array | `5f0335984d072c5b94bbc5e28bc9ff9a634310d274551e4838c1462112c58db9` |
| Host | one preflight, 9.2 percent mean CPU and 11,330 MiB free (floor 8,192); 456 pressure samples, host free minimum 5,093 MiB during the run, no swap |

## What the result covers

The candidate combines two components. Legally dead material, exactly as `Board.isInsufficientMaterial()` defines it, scores 0. Heuristic drawish configurations (K+N+N v K, K+B+B v K+B, K+R+B v K+R, and opposite-coloured bishops with a pawn difference of at most one) are scaled by 4/64 to 24/64. The SPRT measured the combination only. It does not establish the effect of either component alone, and no ablation, retuning or longer time control was run.

## Files

| File | Content |
|---|---|
| `provenance-prepared.json`, `provenance.json` | prepared and final run records: hashes, parameters, completion `COMPLETE_BOUNDARY`, exit code 0, authoritative (native Windows) |
| `match.log.gz`, `match.pgn.gz` | Cute Chess log and PGN, gzip without timestamps |
| `postprocess/` | the light post-processing pass: opening statistics, diagnostics, validation report |
| `monitor/` | the preflight, the pressure samples and the monitor summary |
| `watch.out` | first game time and wrapper exit |
| `driver/candidate_sprt.py` | the driver that built the launcher command |

Not kept: the argument manifest, console logs and shell launcher, because they name host executables by absolute path.
