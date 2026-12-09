# Manifest of the cumulative SPRT, develop against v0.7.0 (2026-12-09)

Records of `../2026-12-09-cumulative-release-sprt-v070.md`. Native Windows run of `tools/sprt_linux.py` (develop `c2ea26d` copy) from a run folder outside the repository. The SHA-256 of every file is in `SHA256SUMS` (SHA-256 of that file `8301c9b4e3da1d51df46175305dfed6659848e88227ab01ce8bd53ee78b0dfc2`).

| File | Content |
|---|---|
| `provenance-prepared.json` | the prepared record (`--prepare-only`): launcher, jar, book and argument array hashes, written before the first game |
| `provenance.json` | the final record: the same hashes, times, exit code 0 and the completion state `COMPLETE_BOUNDARY` |
| `match.log` | the Cute Chess log, 444 games started, closing statistics and `H1 was accepted` |
| `match.pgn.gz` | the PGN, gzip without a timestamp: 439 results and 5 games in flight at the boundary (`*`) |
| `monitor/` | `preflight.json` (the one host gate at the 8,192 MiB floor), `pressure.jsonl` (33 samples), `monitor-summary.json` |
| `watch.out` | the hard stop watcher: first game time and the wrapper exit |
| `driver/release_sprt.py` | the driver that built the launcher command for `prepare` and `run` |

Identities: NEW `fd70847988407953a9d1f83bf1efd57dcd7577cbe804b6ff23a57e8eea7763ee` (develop `c2ea26d`), OLD `6897300de233f46d6f2649a3fa026c01acb443f2265fe8fa31711afa97a4574e` (release asset of v0.7.0), opening book `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`.

Not kept: the argument manifest (`arguments.json`), the console logs and the shell launcher, because they name the executables of the host by absolute path. The argument array is pinned by `argument_array_sha256` in both provenance records. The launcher wrapped `release_sprt.py run` in `tools/run_with_monitor.py --min-free-mib 8192` and wrote the stop file of `match.log` 25,200 s after the first game, a stop that was not reached.
