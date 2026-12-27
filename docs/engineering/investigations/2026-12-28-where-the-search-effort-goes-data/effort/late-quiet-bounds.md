records 140, usable 140, errors 0
develop pass equal in entries to the accounting run: 140 of 140
variant late: 7 positions passed the recorder's cap and are counted at the cap
variant lateDeep: 8 positions passed the recorder's cap and are counted at the cap
variant orderLate: 5 positions passed the recorder's cap and are counted at the cap
variant lateAsp: 1 positions passed the recorder's cap and are counted at the cap

### Entries to the same depth, as a ratio (1 - ratio is the measured saving)

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| late quiets, depth 4+, pass 2 / pass 1 (aspiration off) | 0.882 [0.728, 1.063] | 0.741 [0.615, 0.898] | 0.958 [0.722, 1.295] | 0.681 [0.564, 0.836] |
| late quiets, depth 4+, pass 3 / pass 1 | 0.731 [0.570, 0.942] | 0.752 [0.626, 0.940] | 0.803 [0.655, 0.980] | 0.602 [0.502, 0.693] |
| late quiets, all depths, pass 2 / pass 1 | 0.603 [0.472, 0.718] | 0.721 [0.596, 0.886] | 0.978 [0.743, 1.318] | 0.619 [0.491, 0.766] |
| late quiets, all depths, pass 3 / pass 1 | 0.673 [0.500, 0.909] | 0.647 [0.540, 0.810] | 0.787 [0.624, 1.013] | 0.564 [0.478, 0.671] |
| ordering + late quiets, pass 3 / pass 1 | 0.422 [0.352, 0.521] | 0.575 [0.428, 0.806] | 0.532 [0.412, 0.716] | 0.393 [0.338, 0.450] |
| late quiets, all depths, aspiration on, pass 2 / develop | 0.700 [0.558, 0.874] | 0.952 [0.744, 1.275] | 0.836 [0.733, 0.963] | 0.755 [0.624, 0.909] |

### Same best move as the pass without the oracle

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| lateDeep | 24 of 30 | 27 of 30 | 33 of 40 | 35 of 40 |
| late | 23 of 30 | 24 of 30 | 29 of 40 | 32 of 40 |
| orderLate | 22 of 30 | 24 of 30 | 33 of 40 | 34 of 40 |

### Score difference from the pass without the oracle, cp, median / 90%

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| lateDeep | 11 / 77 | 19 / 85 | 9 / 29 | 13 / 39 |
| late | 9 / 25 | 18 / 64 | 12 / 27 | 16 / 40 |

### Quiescence table probe on develop's tree

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| union share under quiescence nodes a table bound answers, avoid % | 0.7 | 0.4 | 0.3 | 0.2 |
| the same, mean share % | 0.7 | 0.4 | 0.3 | 0.2 |

### Entries left after late-quiet hindsight pruning at all depths (late, pass 3): mean share (%)

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| excl.rest | 31.9 | 33.1 | 30.1 | 33.3 |
| excl.order | 36.3 | 34.2 | 39.4 | 36.5 |
| excl.nullfail | 10.1 | 11.3 | 8.2 | 10.2 |
| excl.pvre | 11.5 | 11.1 | 10.8 | 9.2 |
| incl.lateqLmr | 20.9 | 19.4 | 23.3 | 20.5 |
| incl.lateqFull | 38.3 | 36.8 | 44.6 | 39.1 |
| incl.allLate4 | 42.4 | 43.8 | 46.2 | 45.6 |
