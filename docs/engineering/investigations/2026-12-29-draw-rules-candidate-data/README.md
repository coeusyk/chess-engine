# Draw rules candidate, records

For [`2026-12-29-draw-rules-candidate.md`](../2026-12-29-draw-rules-candidate.md).

- `check/`: the independent check. `MaterialOracle.java` and `material-*.txt` judge dead material, `StalemateProbe.java` and `stale-*.txt` the stalemates by number of pieces, `Clock100Probe.java` the nodes at clock 100, `threshold.py` the mates at clocks 92 to 99, `reset.py` the hundredth half move that resets the clock, `fmr_fuzz.py` and `fmr-*` the fuzz. `exposure.py` counts the games, `compare.py` searches the samples (`compare.*` stratified, `uniform-*` random), `attribute.py` finds the correction behind each difference. `benchq-*.txt` has the quiescence nodes of the bench, and `probe_run.py` with `probe-*.txt` the counts of an instrumented copy that is not kept. The scripts take their paths as arguments, `dev` is develop `da1ae749` and `cand` the candidate `0478f171`.
- `screen/`: the scripts of the registered match.

`SHA256SUMS` lists every file but itself.
