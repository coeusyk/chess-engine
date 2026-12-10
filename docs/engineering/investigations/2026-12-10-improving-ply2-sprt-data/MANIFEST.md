# Ply-2 improving fix: native SPRT and time to depth (2026-12-09 to 2026-12-10)

Records of the strength test of PR #468 (candidate `0945a4d`) against the qualified baseline `c2ea26d`. Native Windows run of `tools/sprt_linux.py` from a run folder outside the repository, approved by the owner on 2026-12-09 with bounds [0, 5], at most 10,000 games and a 7 hour hard stop. The SHA-256 of every file is in `SHA256SUMS` (SHA-256 of that file `8cca0d9d0472843b42f7e6fe909068f7c0159b0401f6f15c1061e0b96508cfe7`).

## Result

COMPLETE_CAP after 10,000 games (5,000 complete opening pairs, nothing abandoned or unterminated): 2,886 wins, 2,868 losses, 4,246 draws for the candidate, +0.6 +/- 5.2 Elo, LLR -1.35 against bounds -2.94 and 2.94. Neither hypothesis was accepted. No game was lost on time and no illegal move was played. The first game started at 21:48:49Z and the run ended at 04:10:17Z, inside the hard stop.

| Setting | Value |
|---|---|
| NEW | `8ff8fe5f095dfab0b624e3529a4abd30f9357f4a488fa67827b4d65e17b793da` (`0945a4d`) |
| OLD | `fd70847988407953a9d1f83bf1efd57dcd7577cbe804b6ff23a57e8eea7763ee` (`c2ea26d`, the jar of the cumulative SPRT) |
| Openings | `8moves_v3.epd` `1f055af431656f09ee6a09d2448e0b876125f78bb7b404fca2031c403a1541e5`, random order, seed 20261210, paired |
| Conditions | 5+0.05, one thread each (`--engine-threads 1`), concurrency 6, identical options: Hash 16, PawnHashSize 1, MultiPV 1, Contempt 0, OwnBook false, SyzygyOnline false, EvalType Classical |
| Argument array | `acdfe0db04722f5e360572b1338d35137af4a8ac5c28d78945535b9bc0582d7b` |
| Host | preflight 8.9 percent mean CPU, 12,374 MiB free (floor 8,192); 726 pressure samples, host free minimum 7,095 MiB, no swap |

The first launch at 21:24Z failed its single preflight on CPU (15.79 percent against 15, caused by concurrent offline test builds of this session) and played no game; its record is in `attempt1-preflight-failed/`. The run was launched once more after the host was idle, with the gate unchanged.

## Time to depth (diagnostic, not a rejection rule for this fix)

`time-to-depth/`: paired native `--bench` (31 positions, depth 13, 7 rounds). Median time ratio candidate/baseline 1.199 (1.151 to 1.214), nodes 5,298,830 against 4,439,253 at equal speed per node (447,120 against 446,111 median NPS). `bench_gate.py` returns FAIL above 1.05; by owner decision this does not reject a behaviour-changing fix, and equal-time strength is the criterion.

## Files

| File | Content |
|---|---|
| `provenance-prepared.json`, `provenance.json` | prepared and final run records: hashes, parameters, completion `COMPLETE_CAP`, exit code 0, authoritative (native Windows) |
| `match.log.gz`, `match.pgn.gz` | Cute Chess log and PGN, gzip without timestamps |
| `postprocess/` | the light post-processing pass: opening statistics, diagnostics, validation report |
| `monitor/` | the one preflight, the pressure samples and the monitor summary |
| `watch.out` | first game time and wrapper exit |
| `driver/candidate_sprt.py` | the driver that built the launcher command |
| `attempt1-preflight-failed/preflight.json` | the failed first preflight |
| `time-to-depth/` | the paired native benchmark records and its gate script |

Not kept: the argument manifest, console logs and shell launcher, because they name host executables by absolute path.
