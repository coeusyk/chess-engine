# Deep bench qualification, 2026-12-07

Records behind the extended and milestone bench tiers in `docs/engineering/performance-regression-gates.md`. The native part ran on Windows (Ryzen 7 7700X) through `tools/native-bench-pairs.ps1 -Depth`, driven by `native/qualify.ps1`. The WSL part ran `tools/ReleaseComparisonHarness.java` in one JVM per depth under the shared build lock, driven by `wsl/growth.sh`. WSL node counts are exact and WSL times are indicative only.

## Jars

| jar | SHA-256 | use |
|---|---|---|
| `vex-develop.jar` | `2919d20a2f49d1bc8d03d852f5bd9e722f680a858ee8729d2bbda6c75aedb5ab` | develop sources of bc9fd94, identical engine sources to 082364c; every native run and the WSL growth runs |
| `vex-legality.jar` | `5919cf1176d9962a12dc91519c1bede2c9d7b6e6f6d023f272faae7adcd1a798` | PR #425, built from 8e697e2; sig-d16-legality.tsv |
| `vex-see.jar` | `ef69d26aad89294a9d0b692c9e749d0b066d8c58499b073d19b89cbbd408dc24` | PR #431, built from e38719f; sig-d16-see.tsv |

## Files

| file | bytes | SHA-256 |
|---|---|---|
| `native/d16-aa/jar-sha256.json` | 169 | `55f0617f1db29564c24925985a30f0cb20dc271e583f35a2b1ed45703d274822` |
| `native/d16-aa/preflight.json` | 128 | `39f19012d54329f6e15313590f9d7748c9fce1d62f81bce9f7b389fc1075c05c` |
| `native/d16-aa/runs.json` | 1475 | `8dbcc4f2ded176b993cb3cac769313580fe49bc1d1320217e02b9c1b608d8255` |
| `native/d20-one/jar-sha256.json` | 86 | `f9f9c3fc422c293e08703c05ca7f1b76b35f908e05923760f68eef07b9195c47` |
| `native/d20-one/positions.tsv` | 368 | `04b6017d52b5811b704bf35ea1f9882ecc2d7e3814f154d197b439bbaecbdc0f` |
| `native/d20-one/preflight.json` | 128 | `add470f6b5a58da2a2a716a8bea893f1c0f3c6c7b9eb8c53cc0ed189138297ea` |
| `native/d20-one/runs.json` | 120 | `440d6363b75d8103fbba51f17ca3cc0d37467c0f25a6cff4f310da7491de1f93` |
| `native/qualify.ps1` | 1304 | `f9639bec0bf8a0861017c45daac97a02559e2c90f12b40eb35409221c847a523` |
| `native/variants-aa.json` | 109 | `3191e5e4b8420fe9a128d95013a9e4fdea635eba1696a9edf94bbe45048501c7` |
| `native/variants-one.json` | 55 | `a5c09b9477d3337e730dd7ae8a1257a1d58248d5a82e34c728215d8652ffc966` |
| `wsl/growth.sh` | 824 | `027f99102e3b6fc71ceda7a5fcd5f45ec80afed46794b99202c2182d115ca95c` |
| `wsl/sig-d13-h16.err` | 228 | `f8a326081fb1fa488f887f23e7afe2e5939671f06f8e11e1010a96dc61d1978a` |
| `wsl/sig-d13-h16.tsv` | 3455 | `c4adb1a549bab69cb79385b390669c51363ba346c96f99d32f274add0a687031` |
| `wsl/sig-d14-h16.err` | 228 | `fd2bb5a05e1973b203dd0895b862021fbe892d30fdb6d15b0b63134146be19e0` |
| `wsl/sig-d14-h16.tsv` | 3836 | `8d5aa517eedc1a0d5a5a3aa428e553e71ffdf31fd60283c854cdd019f3b6548b` |
| `wsl/sig-d15-h16.err` | 229 | `bb6336113a67506e180740e5ef9e036790205a5f86d6d59229751ef15d3427ba` |
| `wsl/sig-d15-h16.tsv` | 3916 | `5af68ce68e76900de9cb6692e510b9eb221754b5d41df395a8c49304e55daf30` |
| `wsl/sig-d16-h16.err` | 230 | `11c66df4bb4f6cd7a01f97beda7afb4de81520a87e59a517c3f707f3d3e82c54` |
| `wsl/sig-d16-h16.tsv` | 4019 | `a49c511dc574521204788fe88b4022f41322c72b96dc762d6b6564bee4386347` |
| `wsl/sig-d16-h64.err` | 229 | `d017c2fea321bc41ad2b9b7b61f00df654bb544cd11edc1b7fef34938403c56d` |
| `wsl/sig-d16-h64.tsv` | 4130 | `cd94240d37f8c1dec40e94f2489fb0c27a8301f5c22e48fb9f74d9774236dc73` |
| `wsl/sig-d16-legality.err` | 229 | `7eec568f51d9952c9fb6dd3ed55b78dce7147ca4f245da17d7a61ddf48dbbe1b` |
| `wsl/sig-d16-legality.tsv` | 4017 | `f9675619533e0cb3eb7cbea0c5b0375fc6bc81de9c7169dc4e4779839bcfc474` |
| `wsl/sig-d16-see.err` | 229 | `565325309b68dd9b39f1c6eb53431f64534bcc6aa87470046d92afcf2fbbff57` |
| `wsl/sig-d16-see.tsv` | 4016 | `dc5c61850723a4daa3d3ca76b0c49958574ea021605dbf861036184dec9ec363` |

Not committed, because the PowerShell output embeds local Windows paths: the native `raw-runs.txt` of each part, listed here by size and hash. `native/d20-one/positions.tsv` holds the per-position node counts parsed from the depth 20 one.

| file | bytes | SHA-256 |
|---|---|---|
| `native/d16-aa/raw-runs.txt` | 20150 | `8855d2def7549c173601c2547c75c7ae8b32ac1669758611f26ffb3874ae968c` |
| `native/d20-one/raw-runs.txt` | 2020 | `af63be7bfe553a6eb61553b6ff24cca1729817ecfb18ec777a1dbf9b6b196859` |
