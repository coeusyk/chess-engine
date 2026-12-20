# Stage 0: pre-CLOP king-attack and hanging values against v0.8.1 (2026-12-15)

The records of the 2,000-game paired comparison registered and reported on #509. `SHA256SUMS` lists every file here.

| Item | Value |
|---|---|
| Jar (both sides) | the published `engine-uci-0.8.1.jar`, SHA-256 `360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843` |
| NEW parameters | `assets/pre-clop-phase-b.txt` through `--param-overrides`, echoed by the engine before the first game (see `out/provenance.json`) |
| OLD parameters | production defaults |
| Book, seed | `8moves_v3.epd` (`1f055af431656f09ee6a09d2448e0b876125f78bb7b404fca2031c403a1541e5`), seed 20261234 |
| State | `COMPLETE_CAP`, 2,000 games, 1,000 complete pairs |
| PGN SHA-256 (decompressed) | `b83926789bf46bff85870850322d5dab1f67b09f8bddbad99c749aab55b37322` |
| Result | NEW 591-663-746, pair Elo -12.5 (95 percent interval -24.0 to -1.1) |

Not included, because they hold absolute tool paths: `launch.sh` (`346c050017d10994082407050309b0808f3ec8bfa57fd40fc0d8f57ff2f637bd`) and `out/arguments.json` (`48abff8e8b5730c634728cd09623042a8e16460a67bf4153976c0e1eeefdc819`). The match log, the copies of the match tools and the jar stay in the run folder `stage0-kingatk-20261215` on the bench host.
