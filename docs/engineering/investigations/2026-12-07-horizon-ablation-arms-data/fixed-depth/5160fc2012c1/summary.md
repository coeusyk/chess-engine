Jar SHA-256 `5160fc2012c1086c457f12f0ac7b0eb7a97ba277a093d270d2d26e3e36406088`, depth 16, 34 positions, default arm complete on 32 (capped 2, not run 0, error 0).

Placebo: leader changes {'tempo16': 9, 'tempo18': 9}, P = 9, gate fragile (fragile at 8 or more).

| Arm | Complete | Capped | Not run | Included | Node ratio geomean (min, max) | Above 1 | Time ratio geomean | Evaluated ratio (bench) | Leader changes | Toward / away / lateral | Tier C | Tier D | Active | Dead |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `nmp` | 29 | 3 | 2 | 29 | 3.224 (1.08, 10.74) | 29 | 3.191 | 2.303 | 8 | 2 / 2 / 4 | yes | not applied (placebo gate fragile) | no | no |
| `rfp` | 30 | 2 | 2 | 30 | 3.752 (1.40, 12.99) | 30 | 2.508 | 1.689 | 6 | 2 / 0 / 4 | yes | not applied (placebo gate fragile) | no | no |
| `lmr` | 7 | 19 | 8 | 7 | 10.835 (4.54, 18.72) | 7 | 7.264 | 19.436 | 2 | 1 / 0 / 1 | yes | not applied (placebo gate fragile) | no | no |
| `grp_rfp_nmp` | 4 | 24 | 6 | 4 | 20.152 (12.48, 24.65) | 4 | 9.236 | 6.886 | 0 | 0 / 0 / 0 | yes | not applied (placebo gate fragile) | no | no |
| `tempo16` | 31 | 1 | 2 | 31 | 0.886 (0.42, 1.79) | 13 | 0.855 | - | 9 | 3 / 1 / 5 | n/a | n/a | no | no |
| `tempo18` | 32 | 0 | 2 | 32 | 1.097 (0.40, 9.67) | 19 | 1.075 | - | 9 | 5 / 1 / 3 | n/a | n/a | no | no |
| `razoring` | 31 | 1 | 2 | 31 | 1.395 (0.73, 3.59) | 24 | 1.178 | 1.093 | 7 | 1 / 1 / 5 | no | not applied (placebo gate fragile) | no | no |
| `futility` | 32 | 0 | 2 | 32 | 1.189 (0.41, 2.99) | 20 | 1.135 | 0.997 | 11 | 5 / 3 / 3 | no | not applied (placebo gate fragile) | no | no |
| `lmp` | 32 | 0 | 2 | 32 | 1.032 (0.51, 5.05) | 17 | 1.226 | 1.519 | 8 | 4 / 2 / 2 | no | not applied (placebo gate fragile) | no | no |
| `grp_razoring_futility` | 31 | 1 | 2 | 31 | 1.698 (0.80, 10.24) | 27 | 1.438 | 1.105 | 5 | 2 / 1 / 2 | yes | not applied (placebo gate fragile) | no | no |
| `grp_futility_lmp` | 30 | 2 | 2 | 30 | 1.132 (0.18, 5.95) | 19 | 1.382 | 1.808 | 11 | 6 / 2 / 3 | no | not applied (placebo gate fragile) | no | no |
| `see_prune` | 31 | 1 | 2 | 31 | 1.148 (0.31, 8.73) | 16 | 1.162 | 1.051 | 8 | 3 / 1 / 4 | no | not applied (placebo gate fragile) | no | no |
| `singular` | 32 | 0 | 2 | 32 | 0.753 (0.08, 2.48) | 6 | 0.743 | 0.828 | 12 | 5 / 3 / 4 | no | not applied (placebo gate fragile) | no | no |
| `check_ext` | 32 | 0 | 2 | 32 | 0.424 (0.06, 1.69) | 5 | 0.484 | 0.658 | 8 | 1 / 1 / 6 | no | not applied (placebo gate fragile) | no | no |
| `aspiration` | 29 | 3 | 2 | 29 | 1.118 (0.46, 3.57) | 17 | 1.083 | 0.979 | 7 | 3 / 0 / 4 | no | not applied (placebo gate fragile) | no | no |
| `corr_hist` | 31 | 1 | 2 | 31 | 1.306 (0.50, 12.58) | 23 | 1.233 | 0.988 | 11 | 6 / 2 / 3 | no | not applied (placebo gate fragile) | no | no |
| `quiet_hist` | 31 | 1 | 2 | 31 | 1.362 (0.49, 5.03) | 22 | 1.175 | 1.125 | 8 | 3 / 2 / 3 | no | not applied (placebo gate fragile) | no | no |
| `q_delta` | 31 | 1 | 2 | 31 | 1.094 (0.35, 4.70) | 18 | 1.038 | 1.004 | 8 | 4 / 2 / 2 | no | not applied (placebo gate fragile) | no | no |
| `q_see` | 30 | 2 | 2 | 30 | 1.108 (0.23, 5.00) | 14 | 1.332 | 0.975 | 8 | 3 / 2 / 3 | no | not applied (placebo gate fragile) | no | no |

Ratios are arm over default at depth 16 on the positions both completed. Capped and not run positions carry no ratio and are not counted as complete.
