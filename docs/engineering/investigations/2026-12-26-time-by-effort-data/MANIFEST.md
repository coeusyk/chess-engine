# Data of the time by effort study

Record: [2026-12-26-time-by-effort.md](../2026-12-26-time-by-effort.md). `SHA256SUMS` covers the files here.

## Fixed before results

| File | Content |
|---|---|
| `plan.md`, `plan-amendment-1.md` | The registered plan and its one amendment |
| `plan.sha256` | Their hashes. The plan was hashed before any data, the amendment before any simulation |
| `code.sha256` | Hashes of the scripts and the trace patch, taken before the held out half was seen. `run_trace.sh` and `run_rest.sh` here differ from the run copies in one line (the jar lookup), so the hash of `run_rest.sh` no longer matches. `analysis.py` was changed afterwards for the correction below (the clamp, off by default), so its hash no longer matches either. The copy that ran is in the first commit of this record, and the changed one still writes the four registered tables byte for byte |

## Correction after the held out half was seen

| File | Content |
|---|---|
| `correction.py` | The fit grid again with the clamp of `TimeManager.setStabilityScale`. It evaluates the held out half only if another cell is chosen, which did not happen |
| `fit-grid-clamped.tsv` | All 30 cells with the clamp. 20 rows differ from `fit-grid.tsv`, all with F = 0.4 |

## Tables

`check.py` recomputes the chosen cell, the held out rates, the pooled differences with their bounds, the decision and the detectable difference from these, and fails when a line is not in `analysis.txt`. It also chooses the cell from the clamped grid and fails if the choice or a row outside F = 0.4 changes.

| File | Content |
|---|---|
| `positions.tsv` | One sampled position per game: source game and ply, clock state, PGN time and depth, FEN |
| `fit-grid.tsv` | All 30 cells on the fit half, per evaluator |
| `heldout.tsv` | The chosen cell on the 1,478 held out positions: calls used, the move of each arm and whether it differs from the full budget move. Control values between 0 and 1 are interpolations between the two control factors around the matched budget |
| `static-loss.tsv` | Changed moves, both child positions searched to 1,000,000 calls, clipped to 1,000 cp |

## Outputs

| File | Content |
|---|---|
| `q1.txt` | Clock use in the two source matches |
| `analysis.txt` | Full output of the registered analysis, with the share tables and both time control rows |
| `check-sim.txt` | Simulator against the real search |
| `loss.txt` | Static loss summary |

## Scripts

`positions.py`, `harness/Trace.java`, `harness/Hard.java`, `run_trace.sh`, `run_rest.sh`, `check_sim.py`, `analysis.py`, `loss.py`, `export.py`, `check.py`. `trace.patch` is the temporary root logging in `Searcher` that `Trace.java` needs. It applies to `722c336a` and is not part of the engine.

## Not committed

The raw search logs (about 23 MB) and the two source match files. Their hashes are in `raw.sha256`.
