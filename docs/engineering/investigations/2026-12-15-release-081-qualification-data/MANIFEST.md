# #475 acceptance and v0.8.1 candidate qualification: run records (2026-12-12 to 2026-12-14)

The records of the four native matches and the release prerequisites described in `dev-entries/phase-24.md` (entry "#475 accepted, and the v0.8.1 candidate qualified against the published v0.8.0"). Registrations and results are on #475 and #504. `SHA256SUMS` lists every file here. Each folder is a copy of the run folder of the same name on the bench host. The jars stay there.

| Folder | Run | Seed | State | PGN SHA-256 (decompressed) |
|---|---|---|---|---|
| `sprt-475-20261212` | #475 acceptance SPRT, stopped for a host shutdown | 20261230 | `INTERRUPTED`, 964 games, not read | `4a76f729a1619771f6a2e463a5e24d2c0f1d6b51cbdfba08480a79f588dc4ed0` |
| `sprt-475-20261213` | #475 acceptance SPRT, restart | 20261232 | `COMPLETE_BOUNDARY`, H1 at 3,177 games | `c843bab4bcfce898d829bec426b74a05f08c92b40e3fa61a77222adef1f1e59f` |
| `ltc-475-20261213` | #475 confirmation, 60+0.6 (first launch failed the preflight, in `out/attempt-1-preflight-failed/`) | 20261231 | `COMPLETE_CAP`, 400 games, 212.5 points | `ddcec0af6c81686210fa97d8cf7233224b5ea5e09dbaec50a5d648c8d3137ffb` |
| `release-081/sprt` | v0.8.1 candidate `bfc4afe` against the published v0.8.0 (first launch failed the preflight, in `out/attempt-1-preflight-failed/`) | 20261233 | `COMPLETE_BOUNDARY`, H1 at 979 games | `1bda82bdd42ee7f4cbad6901ca09827cea5df51a4fb8464393b5992d454ee34a` |

`release-081/bench` holds the depth-13 benches of v0.8.0 and the candidate. `release-081/ttd` holds the native time-to-depth variants, gate script, raw runs, preflight and verdict.

Jars: #475 candidate `7c1570d` `5f2cd96f211cb898db2cb2bfc31ef0c2d920ad0e34349ca892adcd739f2b0133`, frozen baseline `51a56af` `316641aba76718fcfb9bac761aa9b295ec248691f0408f1ab2659a2b8be86c29`, v0.8.1 candidate `bfc4afe` `fd9e08841845417a96ff0f80b2fc7d2972fd3d2574e5d304c2bcf8fbab4b5c60`, published v0.8.0 `d14ddf352b5c14cf74df1299de59e4818592fcd3e3af3317181c91406708d7ed`. Books: `8moves_v3.epd` `1f055af431656f09ee6a09d2448e0b876125f78bb7b404fca2031c403a1541e5` (the #475 runs), `noob_3moves.epd` `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347` (the release SPRT).

Not included, because they hold absolute tool paths, listed by SHA-256:

| Folder | `launch.sh` | `out/arguments.json` |
|---|---|---|
| `sprt-475-20261212` | `9fdc6d6b462ef3a861b3d90477295a3431725b186f2c7189200126d11ebf2fc1` | `0842f7e7cd1d805c4709671ca8367ae5978e08d391fd7d68ac86a7ed79f9a14e` |
| `sprt-475-20261213` | `9fdc6d6b462ef3a861b3d90477295a3431725b186f2c7189200126d11ebf2fc1` | `bf3d89327a649d10e8f2af318d8fa819225835191ef3e6c2a65c588309b8890e` |
| `ltc-475-20261213` | `ab8e79df12e59017cd10ac0c30e0b98604a7cc778c9c035898f7a06cf34d3bb1` | `da5863ef4e84f387d6bd3958bca14cdc21179a4c63ef381cc859513899b6feef` |
| `release-081/sprt` | `17ddf7d7e1cd93ec3410aa5625a5a9431ac74196991ba01d20a5da11e026eabf` | `15119a44f80f0aa8cfea7dfeacaae5c38c01b75bde44eac28ec8bc3272194634` |

The match logs, the copies of the match tools and the jars stay in the run folders on the bench host.
