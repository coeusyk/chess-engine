# Verification of the c2-blind-spot result

2026-12-27. Adversarial check from the lab branch (`lab/patch.py`, `study.py`, `held.py`, `report.py`, `judge.py`), the preregistration and the downloaded rows. All recomputation was done with separate short scripts on the raw TSV files. No engine was run and no Actions run was started.

## Reproduced

- Screen totals at 1,000,000 entries: develop 729 and 769, #593 757 and 795 (32 gained and 4 lost, 35 and 9), #588 728 and 768 (10/9 and 11/10 lost/gained). All match the saved screens of the two candidates, so the instrumented candidate builds agree with the earlier screens. Instrumented develop: 31 of 31 identical with both evaluators (`run-52161408315/p0/console-p0.txt`).
- Lost, gained and net of the four move order seeds, U4, U8, D4, D8, G and sd of log2: all as reported.
- Found by all 5 develop orders 688 and 734, by none 271 and 247, by some 91 and 69.
- Rule R: develop against develop 4 of 36 and 5 of 43. Ply 109: 3.76M and 16.7M, median ratios 1.27 and 1.02.
- Demonstrated position: median 4.95 over 25 orders (19 above 3x), 5.42 over 9 fresh orders, p 0.0039.
- Resampled 9 against 9 on round 1 rows: fires for #593 in 86 percent of 1,000 draws (reported 83 percent of 4,000). No script for this is in `lab/`.

## Attempts to refute that failed

- Longer-than-known mates counted as success (the measure is the first mate of any length, not the known mate): restricting to positions where both first mates are not longer than known leaves G of #593 at 0.871 and 0.874 and its tail unchanged or lighter.
- Heavy tail hidden in a subset: among mates in 3 or less #593 has 0 positions at 4x slower with both evaluators (null 6 to 9). Among positions develop needs 100,000 entries or more for, G is 0.72 and 0.70 and there is no position at 8x.
- Null too wide: #588, which perturbs less than #593 (sd 0.42 to 0.45), has 4 and 3 positions at 8x against 1 and 2 for #593.

## What does not hold as stated

1. Rule S "0 develop alarms on 43 positions" counts one direction only (seeds 211-219 against 201-209). With the labels swapped, which is equally a develop against develop comparison, S fires on 1 of 43: classical index 2, median ratio 41x, p 0.0039, the same p as #593 on the demonstrated position. Over rounds 2 and 3 and both directions S fired 2 of 158, about its nominal level and not below it. The rank test alone fired on 5 of 43 positions in one direction or the other in round 3 (nominal about 2 percent two-sided). This was not explained.
2. Rule S has no out-of-sample true positive. It fired for #593 on 0 of 79 held-out positions (36 in round 2 and 43 in round 3) and on the position used to choose it. The table heading "not used to choose S" includes that position.
3. The 1 percent level holds for develop against re-seeded develop. A neutral code change is not exchangeable with develop on a given position, so the false alarm rate for a neutral candidate is not established.
4. CI assertion frequency. `UciGoMateTest` has two separate 30 second waits (first longer mate, then depth plus 2). The limit that failed applies to the interval between them, not to the total entries. On the interval, the round 1 develop orders are above 3x in 1 of 24, not 3 of 24 (two more are at 2.9 and 3.0). Round 3 did not record first mate entries, so 7 of 42 cannot be restated. "A neutral change can fail it" stands (one order at 11.3x against #593's failing 4.4x). "Between 1 in 40 and 1 in 6" is not supported at the upper end.
5. Preregistered rule for rival R1 ("falsified if no develop seed exceeds 3x") was not met: develop seeds did exceed 3x. The report does not say so. The rejection of "purely a draw" rests on R2, which was met.
6. The mate in 3 or less still missed by the null was judged at 6,000,000 entries. The screen criterion used 10,000,000.
7. Only one null was run. The task also named another hash size. The set-level negative is conditional on the move order null, although the #588 comparison above points the same way.
