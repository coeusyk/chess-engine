Mean final gain in Elo against production over 60 evaluation instances per row (headroom 30 Elo, 0 = no gain), the share of runs whose final vector is worse than the start in parentheses, and the paired SPSA minus regression difference with its standard error.

### 6 parameters, 4,800 games

Chosen on the tuning seeds: regression {'g': 16, 'shrink': 1.0, 'trust': 0.4, 'ridge': 0.5}, SPSA {'g': 64, 'a': 0.002, 'c': 0.35}.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -22.8 (77%) | -4.9 (53%) | +24.3 (2%) | +22.0 (0%) | -2.3 +/- 0.8 |
| even/nonideal | -19.2 (77%) | -1.8 (45%) | +20.7 (0%) | +20.3 (0%) | -0.4 +/- 1.0 |
| concentrated/quadratic | -10.0 (55%) | -2.0 (47%) | +23.0 (0%) | +23.8 (0%) | +0.9 +/- 0.8 |
| concentrated/nonideal | -10.6 (63%) | +1.2 (45%) | +21.0 (0%) | +23.5 (0%) | +2.6 +/- 0.8 |

### 6 parameters, 24,000 games

Chosen on the tuning seeds: regression {'g': 16, 'shrink': 1.0, 'trust': 0.15, 'ridge': 0.5}, SPSA {'g': 64, 'a': 0.002, 'c': 0.35}.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -20.6 (82%) | -2.8 (43%) | +28.6 (0%) | +27.2 (0%) | -1.4 +/- 0.3 |
| even/nonideal | -14.7 (67%) | -6.0 (52%) | +28.0 (0%) | +27.0 (0%) | -1.0 +/- 0.2 |
| concentrated/quadratic | -11.5 (58%) | +2.4 (35%) | +27.7 (0%) | +27.4 (0%) | -0.3 +/- 0.3 |
| concentrated/nonideal | -8.2 (58%) | +0.7 (40%) | +26.9 (0%) | +27.3 (0%) | +0.4 +/- 0.4 |

### 13 parameters, 4,800 games

Chosen on the tuning seeds: regression {'g': 64, 'shrink': 1.0, 'trust': 0.15, 'ridge': 0.5}, SPSA {'g': 64, 'a': 0.002, 'c': 0.35}.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -42.5 (92%) | -23.0 (85%) | +13.5 (2%) | +10.7 (2%) | -2.7 +/- 1.1 |
| even/nonideal | -33.1 (90%) | -24.5 (92%) | +12.7 (7%) | +12.3 (2%) | -0.4 +/- 1.1 |
| concentrated/quadratic | -9.4 (53%) | -3.9 (55%) | +21.5 (0%) | +22.2 (0%) | +0.7 +/- 0.6 |
| concentrated/nonideal | -20.6 (80%) | -5.7 (50%) | +20.0 (0%) | +19.3 (0%) | -0.7 +/- 0.8 |

### 13 parameters, 24,000 games

Chosen on the tuning seeds: regression {'g': 16, 'shrink': 1.0, 'trust': 0.4, 'ridge': 0.5}, SPSA {'g': 64, 'a': 0.002, 'c': 0.35}.

| Response | Existing 16 games | Existing 64 games | Regression | SPSA | SPSA minus regression |
|---|---|---|---|---|---|
| even/quadratic | -38.4 (95%) | -27.5 (90%) | +23.2 (0%) | +20.3 (0%) | -2.8 +/- 0.6 |
| even/nonideal | -32.5 (95%) | -19.7 (87%) | +21.1 (0%) | +20.4 (0%) | -0.7 +/- 0.7 |
| concentrated/quadratic | -5.0 (47%) | +4.1 (30%) | +23.2 (0%) | +25.1 (0%) | +2.0 +/- 0.5 |
| concentrated/nonideal | -13.1 (67%) | -2.9 (57%) | +23.4 (0%) | +24.8 (0%) | +1.4 +/- 0.5 |

