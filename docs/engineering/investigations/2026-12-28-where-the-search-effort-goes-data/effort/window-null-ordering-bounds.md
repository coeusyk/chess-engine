records 140, usable 140, errors 0
variant aspOrder: 2 positions passed the recorder's cap of 9000000 entries and are counted at the cap
variant noasp: 5 positions passed the recorder's cap of 9000000 entries and are counted at the cap
variant all: 4 positions passed the recorder's cap of 9000000 entries and are counted at the cap
first pass of the asp variant equal in entries to the accounting run: 140 of 140

### Entries to the same depth, as a ratio (1 - ratio is the measured saving)

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| perfect window / develop | 1.002 [0.820, 1.196] | 1.454 [1.151, 1.914] | 0.987 [0.860, 1.114] | 1.001 [0.853, 1.212] |
| no null move where it failed / develop | 0.846 [0.680, 0.998] | 1.295 [1.135, 1.480] | 1.050 [0.918, 1.193] | 1.002 [0.875, 1.166] |
| perfect window + known cut move first, pass 2 / develop | 0.876 [0.731, 1.074] | 0.998 [0.779, 1.365] | 0.806 [0.719, 0.890] | 0.710 [0.637, 0.795] |
| perfect window + known cut move first, pass 3 / develop | 0.695 [0.542, 0.871] | 0.905 [0.717, 1.187] | 0.781 [0.699, 0.886] | 0.660 [0.594, 0.735] |
| ordering on top of the perfect window (pass 3 / perfect window) | 0.694 [0.589, 0.810] | 0.623 [0.513, 0.746] | 0.791 [0.699, 0.927] | 0.660 [0.539, 0.799] |
| aspiration off / develop | 0.966 [0.731, 1.262] | 1.024 [0.805, 1.296] | 0.985 [0.803, 1.197] | 1.038 [0.854, 1.263] |
| ordering with aspiration off (pass 3 / pass 1) | 0.780 [0.625, 0.995] | 0.861 [0.715, 1.089] | 0.898 [0.714, 1.188] | 0.617 [0.524, 0.719] |
| all three, pass 3 / develop | 0.667 [0.518, 0.865] | 0.976 [0.761, 1.307] | 0.865 [0.693, 1.127] | 0.689 [0.605, 0.793] |

### Positions with fewer entries than develop

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| perfect window | 12 of 30 | 9 of 30 | 22 of 40 | 24 of 40 |
| null oracle | 15 of 30 | 7 of 30 | 18 of 40 | 19 of 40 |
| window + ordering, pass 3 | 26 of 30 | 23 of 30 | 29 of 40 | 37 of 40 |
| all three | 25 of 30 | 20 of 30 | 30 of 40 | 35 of 40 |

### Same best move as develop at the same depth

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| perfect window | 25 of 30 | 21 of 30 | 31 of 40 | 31 of 40 |
| null oracle | 27 of 30 | 23 of 30 | 27 of 40 | 30 of 40 |
| window + ordering, pass 3 | 25 of 30 | 21 of 30 | 28 of 40 | 33 of 40 |
| aspiration off | 26 of 30 | 21 of 30 | 30 of 40 | 32 of 40 |
| all three | 23 of 30 | 22 of 30 | 29 of 40 | 32 of 40 |

### Failed aspiration passes per search

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| develop | 4.83 | 9.80 | 4.12 | 7.15 |
| perfect window | 4.13 | 9.40 | 4.22 | 6.25 |
| window + ordering, pass 3 | 2.30 | 4.67 | 2.20 | 2.62 |

### What is left with all three perfect mechanisms (all, pass 3): mean share of its entries (%)

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| excl.rest | 47.0 | 39.8 | 48.6 | 45.5 |
| excl.asp | 15.6 | 27.8 | 8.9 | 19.3 |
| excl.order | 14.7 | 11.4 | 16.0 | 13.1 |
| excl.nullfail | 2.8 | 2.7 | 3.2 | 2.9 |
| excl.pvre | 10.0 | 8.0 | 9.7 | 7.0 |
| excl.redrep | 1.3 | 0.9 | 0.9 | 0.7 |
| excl.singNot | 4.3 | 3.7 | 3.3 | 3.7 |
| excl.singIs | 3.6 | 5.2 | 8.8 | 7.4 |
| incl.order | 24.3 | 22.9 | 22.8 | 21.1 |
| incl.nullfail | 4.8 | 5.3 | 4.9 | 5.0 |
| incl.lateqLmr | 46.3 | 45.9 | 46.3 | 45.3 |
| incl.lateqFull | 33.0 | 35.3 | 37.6 | 34.1 |
| incl.allLate4 | 64.2 | 62.7 | 65.6 | 63.3 |

### Score change that the aspiration window has to cover, depth 4 and above (cp)

| | bench31 classical | bench31 nnue | middle40 classical | middle40 nnue |
|---|---|---|---|---|
| to the previous depth: median / 75% / 90% | 11 / 22 / 35 | 18 / 34 / 52 | 10 / 19 / 35 | 15 / 29 / 48 |
| to two depths back: median / 75% / 90% | 15 / 27 / 53 | 22 / 42 / 68 | 12 / 26 / 48 | 17 / 37 / 69 |
| share of iterations outside 25 cp of the previous score (%) | 21 | 35 | 17 | 33 |
