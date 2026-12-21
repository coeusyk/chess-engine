# Launch note: `s512_base` against Empyrean I (`#562`)

Status: **NOT READY TO LAUNCH.** `sprt.ps1 -PrepareOnly` passed and wrote `arguments.json`, and `adjudication_check.py --self-test` passed, but `tools/evaluator_check.py --preflight-only` returned exit code `2` because `tools/sprt.ps1` does not emit `dir=` in its `-engine` blocks. Do not start this match until that gap is resolved and `evaluator_check.py --preflight-only` exits `0`.

## Six verification items (`docs/engineering/strength-testing-policy.md`)

1. **New engine:** `NEW` (first `-engine` block) is `s512_base.nnue` (H=512). `OLD` (second `-engine` block) is released Empyrean I (`empyrean-1.nnue`, H=256). Cute Chess prints `Score of NEW vs OLD`, so positive Elo favors `s512_base`.
2. **Statistical test:** SPRT (`-sprt elo0=0 elo1=10 alpha=0.025 beta=0.025`), Bonferroni `m = 2` for at most two candidates.
   - LLR bounds for `alpha = beta = 0.025`: **-3.664** and **+3.664**.
   - **H0:** `s512_base` is not stronger than Empyrean I (0 Elo).
   - **H1:** `s512_base` is 10 Elo stronger than Empyrean I.
   - Acceptance shows a gain above 0 Elo, not that the gain equals 10 Elo. Rejection rejects a gain of 10 Elo, not that `s512_base` is weaker.
3. **Cap:** `-games 10000` (10,000 games maximum; wall-clock stopping limit 8 hours). Reaching the cap or time limit without crossing a bound is recorded as undecided and never extended, restarted, or pooled.
4. **Identities (verified on both WSL and native Windows):**
   - Engine jar (both sides): `engine-960071cb.jar`, SHA-256 `2ce46f239f22c4f420608eec27e51644e5b1f6542379ec175a75c94cde89ac90`
   - `NEW` network: `s512_base.nnue`, uuid `s512_base`, SHA-256 `177ec9ae48d26f47f094231d115a75deb4d93420ea5b5376abf186acc0ca0f07`
   - `OLD` network: `empyrean-1.nnue`, uuid `vex-own-1`, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`
   - Opening book: `noob_3moves.epd`, SHA-256 `2011193b4854e9a8cfdc05312ca2dbaffa6ceae3abbdee20e2ead2a18a603347`, `order=random`, `plies=4`, `-srand 2026122101`
   - Options on both sides: `Threads=1`, `Hash=16`, `EvalType=NNUE`, `StrictNnue=true`. Only `EvalFile` differs (`s512_base.nnue` vs `empyrean-1.nnue`).
   - JVM arguments on both sides: `--add-modules jdk.incubator.vector`.
   - Java runtime: OpenJDK 21.0.10 (Zulu21.48+17-CA, 64-Bit Server VM). Cute Chess: `cutechess-cli 1.5.1` (Qt 6.8.3, Windows 11 Version 26H2/x86_64). CPU: AMD Ryzen 7 7700X 8-Core Processor.
5. **Unchanged constraints:** `-concurrency 6`, `Threads=1`, `tc=5+0.05`, `-repeat`, `Hash=16`, `-recover`, `-resign movecount=5 score=400 twosided=true`, `-draw movenumber=40 movecount=8 score=10`. Host gate via `tools/run_with_monitor.py --min-free-mib 8192 --process-top 15` (mean CPU at most 15 percent before start).
6. **Prediction (from plan sections 1 and 4):**
   - Native identical-tree width cost (`pad512` vs `e1`): `1.0999x` time (about 10 percent slower). Under the planning assumption that doubling speed is worth roughly 60 Elo, the width costs roughly 8 Elo at a fixed clock, so the better offline fit has to earn more than that.
   - Expected games (approximate, independent-game simulation from `sprt_sim.py` at 33 percent draw rate; paired simulations in `paired_sim.py` at 41 percent draw rate and pair variance ratio 0.91 to 0.95 give 4,775 to 4,807 at 0 Elo and 4,970 to 5,180 at +10 Elo):

| True Elo | Accepted | Rejected | Undecided at 10,000 | Mean games |
|---:|---:|---:|---:|---:|
| -10 | 0.000 | 1.000 | 0.000 | 1,998 |
| 0 | 0.023 | 0.855 | 0.123 | 5,289 |
| +5 | 0.276 | 0.294 | 0.430 | 7,414 |
| +10 | 0.858 | 0.020 | 0.122 | 5,275 |
| +15 | 0.998 | 0.000 | 0.002 | 3,008 |
| +20 | 1.000 | 0.000 | 0.000 | 2,007 |

## Adjudication robustness rule (plan section 4)

- Tool: `docs/engineering/investigations/2026-12-21-empyrean-candidate-qualification-data/adjudication_check.py`
- SHA-256: `b45bbc589706be93a786917e53e88877c36f3b01f930f9f01450b9a0f44a82d4`
- Self-test: `uv run --offline --with chess python adjudication_check.py --self-test` -> `self-test ok`
- Every adjudicated game is judged by its final position: Syzygy 3 to 5 men up to 5 pieces; Stockfish 18 above 5 pieces (200,000-node screen, 20,000,000 nodes for every position not cleared).
- Adjudicated win: confirmed at `+300 cp` or more, wrong at `+50 cp` or less (corrected to draw, or loss at `-300 cp` or less). Adjudicated draw: confirmed within `50 cp`, wrong at `300 cp` or more for either side (corrected to win of the better side). Between is uncertain and corrects nothing.
- **Recorded LLR bound (`alpha = 0.025`):** `+3.664` (accept) or `-3.664` (reject).
- **Corrected LLR bound (`2 * alpha = 0.05`):** `+2.944` (accept) or `-2.944` (reject).
- If a recorded bound is reached but the corrected LLR falls short of `2.944` in magnitude, the verdict is **undecided**.

## Blocker before launch

`tools/evaluator_check.py --preflight-only` returned exit code `2` on the generated `arguments.json`:

```text
evaluator check refused before any search:
  NEW: the manifest names no working directory (dir=), so the replay would start in the caller's directory
  OLD: the manifest names no working directory (dir=), so the replay would start in the caller's directory
```

`tools/sprt.ps1` (and `tools/sprt_linux.py`) do not emit `dir=` in `-engine` blocks; only `tools/external_match.py` emits `dir=`.

## Launch command (only after blocker is resolved and owner explicitly authorizes the match)

From WSL in the native checkout root (where `VEX_LOCK`, `VEX_PWSH`, `VEX_QUAL_DIR`, `JAVA`, `CUTECHESS`, `WSLENV`, and `RUN` are set):

```bash
flock -x -w 3600 "$VEX_LOCK" python3 tools/run_with_monitor.py --out-dir "$RUN/monitor" --min-free-mib 8192 --process-top 15 -- \
  "$VEX_PWSH" -NoProfile -File "$(wslpath -w "$RUN/launch.ps1")"
```

Exit status `97` means the host gate failed and nothing started. Do not start this match without explicit owner authorization naming `s512_base`.
