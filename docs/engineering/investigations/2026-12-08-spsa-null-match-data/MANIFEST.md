# Manifest of the SPSA null match data (#410, stage 1)

Run of 2026-12-08 on qualified WSL2 (threads 1), played through `tools/spsa_tune.py match --label null` from the branch `fix/spsa-hash-16` (Hash 16 passed explicitly to both engines). Paths in this folder are relative to the run folder. Every file below is a copy of a file of the run archive, with the two changes listed under "Changes against the run archive". The files are listed with their SHA-256.

## Result

| Item | Value |
|---|---|
| Games | 1,000 (500 complete opening pairs, 0 abandoned, 0 unterminated, 0 time forfeits, 0 illegal moves) |
| NEW (plus) against OLD | 289 wins, 279 losses, 432 draws |
| Score | 50.50 percent (505.0 of 1,000), +0.50 points from 50 |
| Elo | +3.5 +/- 16.2 (Cute Chess, LOS 66.3 percent); 95 percent interval from the trinomial standard error of 1.19 points: -12.8 to +19.7 |
| Verdict of `tools/tuning_qualification.py null` | PASS (valid evidence, score within 50 +/- 2.6 points) |
| First game | 2026-12-08T14:25:20Z |
| Match finished | 2026-12-08T15:04:45Z (launcher exit 0) |
| Wall time | 2,367 s (39.5 min, 1,521 games per hour); hard stop was 1.0 h from the first game |
| Host free memory minimum (`monitor-summary.json`) | 1,785 MiB (30 s samples of the Windows host counter) |
| VM available memory minimum | 5,790.5 MiB |
| Swap in use, maximum | 20 kB, no swap in or out (pswpin and pswpout deltas 0) |
| Host CPU during the match | mean 43.8 percent, maximum 86.0 percent |
| Preflight of the accepted attempt | mean CPU 6.41 percent, free host RAM minimum 6,346 MiB, passed |

## Setup

| Item | Value |
|---|---|
| Engine jar SHA-256 (both sides) | `7e01e952bbd06247f1aa9385accbd4644e75897672348be42ab8f9e3e2a2395e` (`vex.jar`, Implementation-Version 0.7.0, built with `mvn -o -pl engine-core,engine-uci -am package -DskipTests`; the engine sources equal develop `88bbe92`, and no engine file differs between that commit and develop `6bce67d`) |
| Jar not committed | the jar is a build product, its hash is recorded here and in `null/provenance.json` |
| Parameter file (both sides) | `null/plus.txt`, SHA-256 `7dc186b2c52a034a711573256e1b28e2d89ce5a021d146fa5f09df7a19f7441c`: `RFP_MARGIN=80`, `LMR_LOG_DIVISOR_X100=170`. Both engines echoed exactly these values (`param_overrides_echo` in `null/provenance.json`) |
| Config | `config.json`, canonical config hash with the `hash_mb` default of 16 filled in: `de973273f1a7d5ea39dd1f310fa2c4d186f067938b2a639f872f0c294d739bc7` |
| Engine options | Threads=1 and Hash=16 on both sides (`null/provenance.json`, `parameters.new_options` and `old_options`; `option.Hash=16` in `null/arguments.scrubbed.json`) |
| Time control, concurrency, openings | 5+0.05, 6, `tools/noob_3moves.epd` (SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`), `-repeat`, match seed 20261201 |
| Cute Chess | 1.5.1 (`null/provenance.json`, `cutechess.sha256`) |
| Command | `python3 tools/run_with_monitor.py --out-dir RUN/monitor-null -- python3 tools/spsa_tune.py match --config RUN/config.json --jar RUN/vex.jar --openings-file tools/noob_3moves.epd --run-dir RUN --label null --games 1000 --seed 20261201 --new production --old production`, run under `flock` on the shared host lock |
| Verdict command | `python3 tools/tuning_qualification.py null --log RUN/null/match.log --pgn RUN/null/match.pgn --candidate NEW` (output in `verdict.txt`) |

The `match` subcommand does not write `spsa-log.jsonl` (only `run` does), so the run has no spsa log. The settings of the run are recorded in `config.json`, `null/provenance.json` and `null/arguments.scrubbed.json`.

## Attempts

1. Attempt 1 (14:11:38Z): the monitor preflight failed (mean CPU 8.5 percent, free host RAM minimum 3,453 MiB against the floor of 4,096). Nothing started, exit 97. The retry about ten minutes later passed. Files: `failed-attempts/attempt1-*`, `failed-attempts/launch-attempt1.out`.
2. Attempt 2 (after the retry delay): the preflight passed but no game was played. The override file was passed to the engine as a relative path, Cute Chess starts engines in its own working directory, the engines exited at startup and the launcher refused the run (INVALID_EVIDENCE, no game finished). Fixed in the launcher (absolute path), see `docs/engineering/spsa-tuning-loop.md`, known limits. Files: `failed-attempts/attempt2-match.log`, `failed-attempts/launch-attempt2.out`.
3. Attempt 3: the accepted run, all files outside `failed-attempts/`.

## Changes against the run archive

- `null/arguments.scrubbed.json` replaces `null/arguments.json` of the archive. The archive file holds absolute paths of the host (the Cute Chess executable, the jar, the parameter file and the PGN output). In the copy these are `cutechess-cli`, `vex.jar`, `null/plus.txt` and `null/match.pgn`. Every other token is unchanged. SHA-256 of the archive file: `4b17a21cf1ed25a315ae29d7ea3742c26581dff1b5b03a7e512fa5bb4d53dffd`.
- `null/match.pgn.gz` is the PGN compressed with `gzip -9 -n`. SHA-256 of the uncompressed `null/match.pgn`: `f0b182b4ece47cb02a21d16309fd908fad7860e53b31b25836623408c10a4e0a` (the hash the validation report records). It is 2.9 MB uncompressed.
- Omitted from the post processing folder (large): `null/match.postprocess/pgn_diagnostics.jsonl` (11.3 MB, SHA-256 `7033a11716ee329c548077b724b9218c29f07c4eafaff0b47cf842fd5773352b`) and `null/match.postprocess/sprt_opening_stats.csv` (43 kB, SHA-256 `602fc8c0cde9f53be35e3249c36930d94cecb9bf32a34cb2b012dec3036175a9`).
- `watch.out` is the log of the hard stop watcher (first game and exit times). The hard stop was not reached.

## Files and SHA-256

```
a17da8885fc0ca9e85e0224b97f247bc9586b68e5f2520d79514cbc70ec3bb58  config.json
ee93e42f0eeb5c879d1340cd07a3f848bf851c61b727eb77eccd8e34023d67ca  failed-attempts/attempt1-monitor-summary.json
68de20415013f119651b5fe0dad5735dbe527ef98a09328e646545f591002f15  failed-attempts/attempt1-preflight.json
62664970bbda29d3d26656cccbfe272817c3f8d88e1a40de44dbaa7c21fee851  failed-attempts/attempt2-match.log
0f1042c3b8aca672682d83c548a99cea6abfa342e1965d053e48c680d6e386aa  failed-attempts/launch-attempt1.out
209817b8e4da10df330182592f8a260b74d92671067f3448c3e7bd33b7b65e13  failed-attempts/launch-attempt2.out
4b0c6ec95438f463108d154c4887f8beda7c2733d2398812ae1a0abaa0c36982  launch.out
cf8b6173e8f570106a8a066462eb65a7ace3a707a2abae7c448a627894fa8f8e  monitor-null/monitor-summary.json
b026765f9ce6e244692c67a78635f84cb66ab16c201c9ebd286f52b3a9824f6a  monitor-null/preflight.json
5486482e734ab6d527d611658aa11aa7724204031d04c6f9de261fe0af8bb800  monitor-null/pressure.jsonl
5b885864c5ec6ed2e2901840bb5bddfc1ebb15e7add53c23a39c9819c5561781  null/arguments.scrubbed.json
a33419ef13b5b670a692a00fda35aef2711e1e86d57c1edd046adebca11d4a70  null/match.log
5512e424b9337412dfd59a8537b92c215cf3ab7b8dd89244af64d3c3c834af15  null/match.pgn.gz
0b3ca8b261b40ee27991255d93a4d7633517902cec0398ac5688dea27a9161d2  null/match.postprocess/engine_summary.json
207a0a44060c6047d5d39d7d2772b6f775653ec9164adc354bfa3a369229796c  null/match.postprocess/manifest.json
551b2f64fb334a3257bcb3b1038f731566f53d86fe420d578b473ca96b196404  null/match.postprocess/pgn_diagnostics_summary.json
72d1f717982125b135fce319336a6374839faa20fcb2b5529f0edb435a0075ca  null/match.postprocess/phase_coverage.csv
cea4732a48c477022a3863f45a67b908954b9790ce19fe70d7bf68a6f9cb29f0  null/match.postprocess/postprocess_status.json
b6397f29fe99e463d093b3ed2241bc41d2e2fb49ff565482ee621df39de649b5  null/match.postprocess/validation_report.json
7dc186b2c52a034a711573256e1b28e2d89ce5a021d146fa5f09df7a19f7441c  null/plus.txt
c6d77c8b0d6db96b77dabe2187a33b71f50df6c3f32d24ee4fda013938f6020f  null/provenance.json
a7417044202e3917250c692830abdbf6c2cdf8f9958220edf0d7b630ddc0c1ec  verdict.txt
3be728d068ae9e07310c674bf323aef90978915b723bb40c49ea8c82f9c515ef  watch.out
```
