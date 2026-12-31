You are the independent reviewer of a finished engineering study of the Java chess engine Vex. Work read-only on the files in this folder. Do not run any chess engine, do not use the network, and keep every calculation to one process and a few minutes. Small Python scripts for recomputing numbers from the JSON lines files are welcome.

Files: record.md (the claims), plan.md (rules and predictions fixed in advance), data/ (scripts), records/ (raw games and searches), pop.jsonl and pop-kbbk2.jsonl (reference games), pr640.diff and pr641.diff (the two competing corrections), Searcher.java and TranspositionTable.java (with pr641 applied), severity-2026-12-23.json and h512-2026-12-23.md (the earlier verdict).

Check, from the primary data and not from the text:
1. The held-out comparison: records/kbbk-101, kqk-101, krk-101, kbnk-101 with primary, fix, candidate. Recompute means, intervals, games above 60 plies and lost wins, and apply the rule in plan.md (task 3). Is "passes, narrowly" right?
2. The mechanism: records/causal/support.jsonl and deeper.jsonl. Is "demonstrated" justified by the definition in the plan for the claim it is used for, and is that claim worded narrowly enough?
3. The rook ending: records/rook/keep-*.jsonl. Recompute the evaluator and pruning differences at both budgets and in the four other endings. Is the conclusion (evaluation weakness in one class, pruning undecided, does not generalize) supported? Is the explanation by training labels stated with the right strength?
4. The queen endings: records/kqkr-301 and kqkp-301. Apply the rule set in advance. Is "undecided" right, and is the split by ending labelled correctly as after the fact?
5. The screen of h512_s8_a: records/screen. Is "optional level: would pass, default level: fails" right under the requirements in h512-2026-12-23.md, given that the severity judge was not run again?
6. The implementation in pr641.diff: correctness, scope, concurrency with several search threads sharing one table, the 8-bit generation counter wrapping, cost in the hot path, and whether the tests would catch a wrong version. Compare with pr640.diff.
7. The recommendation to prefer #641 over #640, and any claim in record.md that is stronger than its evidence. Missing limits.

Answer with: a verdict for each of the seven points (sound, sound with a correction, unsound) with the numbers you recomputed; then a list of findings ordered by severity (blocking, material, minor), each with file, the exact sentence or line, why it is wrong and what would correct it; then what you could not check. Do not pad the list. If something is right, say so in one line.
