# Non-regression SPRT of the PV-node table cutoff fix (#267 item 2, PR #453)

Run on 2026-12-08 on the qualified WSL2 setup ("WSL, qualified") through `tools/sprt_linux.py`, wrapped by `tools/run_with_monitor.py`. NEW is the integrated PR #453 head 54584ea, and OLD is develop 6bce67d.

| Build | Source | Jar SHA-256 |
|---|---|---|
| NEW | 54584ea (PR #453 merged with develop 6bce67d) | `286e1d0e1c2f882157861cc757bd15e507835ed2f4beb84e867c287e72fba4cc` |
| OLD | develop 6bce67d | `a729c68a56bb8383a287512770bc579c9e97acc85f3fbadd07aae0fa6cfa4089` |

Settings: non-regression bounds elo0 = -10 and elo1 = 0, alpha = beta = 0.05 (LLR bounds -2.944 and +2.944), 5+0.05, Threads=1, Hash 16 on both sides, concurrency 6, `-repeat`, `noob_3moves.epd` (SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`) in random order with seed 453, and a cap of 8,000 games. H0 was that the fix costs 10 Elo or more. H1 was that it costs nothing. A `--prepare-only` run was checked against the policy checklist before launch, and the launched argument array equals the prepared one (array SHA-256 `e545de5da30fbe0206c961c0a6921f64824fbf01829db64cb1889d5bcbbfecf1`).

Result: **H1 accepted** after 1,280 games. NEW scored 403 wins, 360 losses and 517 draws (0.517), Elo +11.7 +/- 14.7, LOS 94.0 percent, draw ratio 40.4 percent, LLR 2.97. Completion state COMPLETE_BOUNDARY: 639 complete opening pairs, 0 abandoned, and 5 games in flight at the boundary (not counted). The match ran from 15:14:59Z to 16:05:33Z (50.6 minutes). The preflight passed (mean CPU 8.0 percent, minimum free RAM 5,449 MiB). During the run the host CPU averaged 45.6 percent, the minimum free host RAM was 1,605 MiB, VM available memory never fell below 5,846 MiB, and there was no swap traffic.

The result says the fix does not cost 10 Elo or more. It makes no claim of a gain, because the test was not built to show one.

Not committed, with the hash of each file at the end of the run:

| File | Reason | SHA-256 |
|---|---|---|
| match.pgn | committed compressed as `match.pgn.gz` | `6b797eaec536e3d28e5bdd9a52d4c83e9065780a4cf372a521a46e90cd905fce` |
| args.json | holds absolute host paths | `e9fddf32aa3d55613b115eef152851671d58407d4ae51d2b0841a2ef84f8b93a` |
| launcher.out | holds absolute host paths | `103fa366caf76b4893f131ae2080e4411e9ba55ac331a3feca766e716fd16eff` |
| pgn_diagnostics.jsonl | postprocess detail, large | listed in `postprocess/manifest.json` |

| File | SHA-256 |
|---|---|
| match.log | `a786046d3c2f516b4aff7598cc02bc28862baf46658ceb56ea380d509284ac19` |
| match.pgn.gz | `9936c7ea6b152ca063e48b66d62eb1e5ab305fa2251137e3958379d6f5c48d35` |
| provenance.json | `081220ad7735f623a8dc7a6fb6f9432417c374db08f22cb98d5adfd679b38e83` |
| monitor/monitor-summary.json | `380e1d3741291e9524b6649f9a9220842e6ac0830d7d4a50028e2fb5ee60016c` |
| monitor/preflight.json | `443a43d68c0d6d01f6fa0effc88ad02d2fd33b4cdb8b2266930891d238973367` |
| monitor/pressure.jsonl | `cea2d6e3c3a9d70a6d9a71af0609ea84ae2b7ed5b7599d66a05e0dd621e25c5c` |
| postprocess/engine_summary.json | `343974b910fa600aea50efb7bceaf5a04fc55c12d88cfa334cc331d0bc6b63ce` |
| postprocess/manifest.json | `83ee94b4919be6ecfd870ffb988ae16e35561251b2f9af0285b619ee8260b842` |
| postprocess/pgn_diagnostics_summary.json | `55f629751fb12a6909df07bbeecffdbd744ec2a5ed7a82db4d3114229fd32fbc` |
| postprocess/phase_coverage.csv | `1d12eb386f2d1e074b6440f144b00053dc3fd13d717c5b29cae965b2005ca6d3` |
| postprocess/postprocess_status.json | `27b97c510b0e49f2cb28450d5dd9b519f14f4525fcbe461c98e8fa0649395d30` |
| postprocess/sprt_opening_stats.csv | `c7a5fb00f253c8011053d7f639be373c316775a703045ce28d722ab8ea3a89a8` |
| postprocess/validation_report.json | `b5bb1886890a1b71a673eebe319c8f8423e921c3deb523769a5054078a53bbb2` |

The provenance record carries `"authoritative": false`, the launcher's generic label for WSL runs. Under CLAUDE.md section 6, a Threads=1 SPRT on the qualified WSL2 setup with these controls can satisfy a strength-validation gate on its own.
