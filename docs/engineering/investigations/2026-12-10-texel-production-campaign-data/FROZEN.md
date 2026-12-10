# Frozen candidate (#481), recorded before `test.epd` and `singular-296` were read

Recorded 2026-12-10, after Stage 2 and before any read of `test.epd` or `confirmation.epd` (`singular-296`).

| Item | Value |
|---|---|
| Candidate | checkpoint-50 of the Stage 2 joint run (Adam iteration 50), selected by the lowest production evaluator MSE on the selection carve |
| Parameter file | `candidate/tuned_params.txt` |
| SHA-256 of the parameter file | `5fff4cdde9345c8f4057875de1595a3b0f61564198d0ab2dedb182dd25eff45d` |
| Frozen K | 1.128359 (calibrated once on `validation.epd` at the production parameters, `--freeze-k`) |
| Free parameters of the run | ISOLATED, DOUBLED, CONNECTED_PAWN, BACKWARD_PAWN, MG and EG (arm A1 only passed the preregistered rule, so the joint run has the A1 free set) |
| Production MSE on the selection carve | start 0.12787198, candidate 0.12746963 |

The Stage 2 joint run and the Stage 1 arm A1 run have byte-identical `tuned_params.txt` (same SHA-256), as expected from one free set, one K, one carve and a deterministic optimizer.

No second selection follows from any later number. `test.epd` is read once, and `singular-296` once, for this file and for the production parameters only.
