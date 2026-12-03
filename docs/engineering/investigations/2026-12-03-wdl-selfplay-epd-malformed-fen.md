# The 82,684 rejected rows of data/wdl-selfplay.epd (2026-12-03)

I hit this while building a sample for the time-use measurement (#356): 82,684 of the 100,000 rows in `data/wdl-selfplay.epd` failed FEN validation. The question was whether those rows are malformed data or whether my validation disagrees with the repository's parsers. The file was only read, never changed.

## What is wrong with the rows

All 100,000 rows have eight ranks. Every one of the 82,684 failures is in rank 1 (the last rank written), and none is anywhere else. In each failing row the rank has lost its trailing run of empty squares: `5K` where `5K2` would sum to eight files, `R1Q2RK` where `R1Q2RK2` would, and an empty string where `8` belongs (27,238 rows end in `/ w` or `/ b`). The missing amount ranges from 1 to 8 squares (32,007 rows miss one, 27,238 miss all eight, the rest 2 to 7). The 17,316 rows that pass are the ones whose rank 1 ends in a piece, so nothing was dropped from them.

Repairing a row means appending the missing digit to rank 1. With that repair every one of the 100,000 rows parses and round-trips through today's `Board.toFen()` to the identical placement field (0 mismatches). So the information is intact; only the last rank's spelling is wrong.

## Where it came from

The file was extracted by `PgnExtractor` from 12 SPRT PGN files and committed on 2026-04-13 (`c3f5cde`). `PgnExtractor` takes its FEN from `Board.toFen()`, and until 2026-07-14 `Board.getCurrentFEN()` flushed a pending empty run only at a piece or a rank separator, so the final rank never got its trailing digit. That was issue #190, fixed in `c580384` ("flush trailing empty squares on FEN's final rank"). The fix commit already says the defect was "masked internally because the only consumer was this repo's own `Board(String)` parser, which never validates a rank sums to 8". So the cause is a writer bug that has been fixed at the source, and this file is output from before the fix.

## Why it matters less than it first looks

The same masking ended on 2026-11-24, when #276 made `Board(String)` reject a rank that does not cover eight squares (`InvalidFenException: expected every rank to cover 8 squares; got '5K'`). Running every row of the file through the current parser gives 82,684 rejections, 17,316 parses, and no other failure.

`PositionLoader` in `engine-tuner` skips any line it cannot parse and logs `Skipped N unparseable lines` at INFO. So a tuner run on this file today would train on 17,316 positions, and they would not be a random 17% of the file: they are the positions whose rank 1 ends in a piece, which means a piece stands on h1. That is a selection on the position, not a sample of it. The entry in `dev-entries/phase-14.md` that says the file "loads cleanly" with 100,000 positions was true when it was written (before #276) and is no longer true.

## Consumers

I looked for anything that reads the file by name or path. There is nothing in code, scripts or tests. The references are in documents only: the Phase 13 roadmap (which planned a WDL Texel run on it), the Phase 14 entry (which closed that plan as deferred and "not used"), and the NNUE reranking audit (which noted it was not usable for the trainer). The Texel corpus that is in use is clean: `data/quiet-labeled.epd` has 0 invalid rows out of 725,000 (it is gitignored, and `tools/quiet-labeled.epd` is the same size and also clean), and the tracked `data/quiet-labeled-augmented.epd` has 0 out of 776,080. No other tracked EPD, FEN or CSV file with FEN rows has an invalid rank. The two other hits of my scan were `pressure-windows.csv` and `pair-audit.csv`, which are not FEN files.

## Conclusion

The rows are genuinely malformed, not a parser disagreement, and the writer bug that made them was fixed and tested in July. There is no consumer today, so there is no confirmed gap and I did not open an issue. The remaining risk is that someone follows the Phase 13 plan, runs the tuner on the file and gets a quietly shrunken, biased corpus with only an INFO line to say so. If that run is ever wanted, regenerate the corpus with the current `PgnExtractor` (the PGNs are in `tools/results`) instead of repairing this one; if a repaired copy is preferred, the repair is the single rank 1 append above and the original should stay untouched. A hard failure above some skip share in `PositionLoader` would be a design change to the tuner and is not proposed here.

## Reproducing

Rank sums, in a few lines of Python over the first field of each row, give 82,684 failing rows, all in the last rank. The parse check is a ten line Java program that loads each row with `new Board(fen)` and compares `toFen()` with the row after appending the missing digit to rank 1; it reports `rows=100000 malformed=82684 parseFail=82684 mismatch=0`. History: `git log -S"expected every rank to cover 8 squares"` finds `ed2b14b` (#276), and `git log -L` on the final flush in `Board.getCurrentFEN()` finds `c580384` (#190).
