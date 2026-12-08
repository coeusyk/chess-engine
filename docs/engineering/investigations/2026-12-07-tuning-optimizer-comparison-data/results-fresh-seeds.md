Mean final gain in Elo against production over 60 evaluation instances per row (headroom 30 Elo, 0 = no gain), the share of runs whose final vector is worse than the start in parentheses, and the paired SPSA minus regression difference with its standard error.

Replication on seeds 101 to 160 with the settings chosen in results.json (evaluation seeds 1 to 60). No setting was selected or changed.

### 6 parameters, 4,800 games

Chosen on the tuning seeds: regression {'g': 16, 'ridge': 0.1, 'shrink': 1.0, 'trust': 0.15}, SPSA {'a': 0.002, 'c': 0.5, 'g': 32}. Their mean gain on the tuning seeds, the maximum over the grid and so optimistic: regression +23.7, SPSA +25.2.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -20.7 (73%) | -3.4 (47%) | +24.1 (2%) | +25.3 (0%) | +1.2 +/- 0.8 |
| even/nonideal | -30.0 (83%) | -7.3 (53%) | +22.6 (2%) | +24.3 (0%) | +1.7 +/- 0.9 |
| concentrated/quadratic | -15.4 (73%) | +2.0 (30%) | +24.0 (0%) | +25.4 (0%) | +1.4 +/- 0.7 |
| concentrated/nonideal | -15.3 (70%) | +0.8 (38%) | +21.8 (0%) | +25.1 (0%) | +3.4 +/- 0.7 |

### 6 parameters, 24,000 games

Chosen on the tuning seeds: regression {'g': 16, 'ridge': 0.5, 'shrink': 1.0, 'trust': 0.15}, SPSA {'a': 0.002, 'c': 0.5, 'g': 64}. Their mean gain on the tuning seeds, the maximum over the grid and so optimistic: regression +28.2, SPSA +28.1.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -18.6 (73%) | -0.4 (48%) | +28.7 (0%) | +28.2 (0%) | -0.6 +/- 0.2 |
| even/nonideal | -9.5 (53%) | +2.8 (38%) | +27.7 (0%) | +28.0 (0%) | +0.3 +/- 0.2 |
| concentrated/quadratic | -2.2 (48%) | +2.5 (35%) | +27.4 (0%) | +27.7 (0%) | +0.3 +/- 0.3 |
| concentrated/nonideal | -7.5 (53%) | +3.2 (35%) | +26.9 (0%) | +27.6 (0%) | +0.8 +/- 0.3 |

### 13 parameters, 4,800 games

Chosen on the tuning seeds: regression {'g': 64, 'ridge': 0.5, 'shrink': 1.0, 'trust': 0.15}, SPSA {'a': 0.002, 'c': 0.5, 'g': 32}. Their mean gain on the tuning seeds, the maximum over the grid and so optimistic: regression +17.6, SPSA +19.3.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -40.1 (97%) | -22.6 (87%) | +11.6 (8%) | +15.9 (0%) | +4.3 +/- 1.2 |
| even/nonideal | -34.4 (97%) | -17.0 (77%) | +14.1 (2%) | +15.2 (0%) | +1.1 +/- 1.1 |
| concentrated/quadratic | -13.0 (65%) | -0.7 (37%) | +20.3 (3%) | +22.7 (0%) | +2.5 +/- 0.7 |
| concentrated/nonideal | -23.2 (75%) | -6.0 (57%) | +18.3 (2%) | +22.7 (0%) | +4.3 +/- 1.0 |

### 13 parameters, 24,000 games

Chosen on the tuning seeds: regression {'g': 8, 'ridge': 0.5, 'shrink': 1.0, 'trust': 0.15}, SPSA {'a': 0.004, 'c': 0.5, 'g': 64}. Their mean gain on the tuning seeds, the maximum over the grid and so optimistic: regression +23.7, SPSA +24.6.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -37.3 (95%) | -25.5 (90%) | +23.0 (0%) | +24.3 (0%) | +1.3 +/- 0.5 |
| even/nonideal | -35.2 (95%) | -14.5 (73%) | +22.2 (0%) | +23.1 (0%) | +0.9 +/- 0.6 |
| concentrated/quadratic | -9.8 (58%) | -3.9 (47%) | +23.6 (2%) | +24.3 (0%) | +0.7 +/- 0.5 |
| concentrated/nonideal | -19.1 (77%) | -4.9 (55%) | +23.7 (0%) | +25.2 (0%) | +1.4 +/- 0.4 |

