# Empyrean I: the V8 output layer in the full engine

Date: 2026-12-19 and 2026-12-20. Plan: revision 5, slice M, of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, committed (`1573d56d`) before any run. Tracking: #535.

## Summary

- **V8 is exact and slightly faster, but fails the peak-memory rule.** On the qualified native host, Empyrean I with V8 peaks 53.3 MiB above Classical on the same jar. The limit is 32 MB (30.52 MiB). Candidate C, measured in the same session, peaks 104.4 MiB above.
- **Every other rule of step 4 passes:**
  - repository gate 0.9955;
  - network speed 0.863 of Classical's;
  - start-up 91 ms slower than Classical.
- **It is the better build on every measured axis.** V8 reaches depth 13 in 0.984 of C's time, with bit-identical scores. Its sustained excess over a 30-second search is about 56 MiB, against C's 79.
- **The memory line stops here.** The failure is outside the narrow band of 30.52 to 45.78 MiB that would have allowed one profiled change, and revision 5 rules out another sweep of output layers and the 1.5 times slower allocation-free one. The remaining trade-off and the question of the budget are set out below for the owner.
- **Working candidate.** By the rule fixed before M3, V8 (`e5db07c7`) is the jar of the informational match against Classical, because its time to depth is within 1.05 of C's.

## What the earlier screen did and did not say

The output-layer screen of 2026-12-19 (`2026-12-19-empyrean-1-output-layer.md`) measured cumulative allocation of the kernel alone, over its first 100,000 calls. Every vector kernel failed its preregistered 1 MiB bar, V8 included (33 to 37 MiB), and that result stands.

The production rule measures something else: extra peak working set of the whole engine process. The owner authorized prospectively testing V8 against that unchanged rule. The two quantities are not interchangeable, and the results show how they differ:

| Measure | C, current vector layer | V8 | Change |
|---|---|---|---|
| Kernel allocation, first 100,000 calls (M2, serialized, three fresh JVMs) | 117.4 to 139.8 MiB | 31.6 to 35.4 MiB | about -74 percent (medians 127.4 and 33.4) |
| Extra peak working set, registered script (M3) | +104.4 MiB | +53.3 MiB | about -49 percent |
| Extra working set, 10 to 30 s of a search (M3 series) | +79 MiB | +56 MiB | about -30 percent |

The process gap shrinks far less than the kernel's garbage. Part of the gap is not this kernel's: with the heap pre-touched, the earlier memory investigation left 18 MiB of off-heap difference. And G1 sizes its young generation from the allocation rate, so pages already touched stay resident.

## The change

There are two commits on the local branch `fix/empyrean-output-layer-v8`, parent `0a1abb9d` (candidate C).

- **`e178d26f`:** `dotCrelu` sums each perspective in its own small method. It loads `short` vectors at half the preferred width, clamps them, widens them once to `int`, and multiplies by output weights that each evaluator widens to `int` once. The `dotFitsInt` gate and the scalar kernel are unchanged.
- **`e5db07c7` (review fix):** the half-width species is taken only from the standard 128, 256 and 512-bit shapes, with a lane-count check. Every other shape uses the scalar kernel. The three tests that call the vector kernel directly assume it is in use.

The network file, the accumulator kernels and the launch options are unchanged.

## Correctness (M1)

All on the final head `e5db07c7` unless noted.

- **Equivalence tests:** 8 of 8 run and pass, none skipped. They cover widths 8 to 512, QA 127, 255 and 1016, the short boundary values, and the QA 1016 fixture corpus. The guard's overflow control was widened from 64 to 128, so that each half overflows on its own and the control stays meaningful.
- **Bench to depth 13:** network 4,511,289 nodes with and without the vector module (the scalar path), Classical 4,393,349. Both are unchanged from C.
- **Parity:** the scores of the 2,000 parity positions and of their colour flips are byte-identical to C's.
- **Accumulators:** 100 of 100 debug searches to depth 11, with 0 desync reports. The node total of this script depends on timing, because it sends the next position after a fixed 1.2 seconds, so it is not compared between runs.
- **Build:** `mvn -B clean verify` passes (970, 173, 45 and 210 tests, 0 failures), and so do the regression, nnue-mode and nnue-golden groups (40, 52 and 5). The first head `e178d26f` gave the same counts.

## Per-call speed and allocation (M2)

The V0 (C) and V8 kernels were measured in three fresh JVMs each, in alternating order, with nothing else running. They were scored on the accumulators of 2,000 real positions. Per call, V8 takes 32.7 ns against V0's 33.6 (0.97). Neither allocates once compiled. Over the first 100,000 calls, V8 allocates 31.6 to 35.4 MiB, against V0's 117.4 to 139.8.

The earlier screen had run beside other work; this repeat confirms its figures (V8 0.97 of V0, 33 to 37 MiB).

## Native step 4 (M3)

The session ran on native Windows from 1:47 to 2:04 AM IST on 2026-12-20, through step 4's own scripts. It started only after the host qualified: 8.6 percent mean CPU over 30 seconds, no other engine and no other heavy application. Each bench script's own preflight also passed: 5.8 to 8.7 percent CPU, about 13,900 MiB free. Every resource-intensive step of this session ran alone, under one lock.

The jars, both built with the network bundled:
- V8 `e5db07c7`: SHA-256 `aa49aa65...`;
- C `0a1abb9d`: SHA-256 `5149695d...`.

Both load Empyrean I from the jar (the engine reports the network's SHA-256 with the source "bundled").

| Rule (step 4, unchanged) | V8 | Limit | Result | C, same session |
|---|---|---|---|---|
| Repository gate: Classical on V8's jar against develop `bfc08c9b`, seven pairs at depth 13, `bench_gate.py` | 0.9955 (same nodes) | at most 1.05 | pass | |
| Network nodes per second against Classical, same jar | 0.863 (369,808 against 428,410) | at least 0.80 | pass | |
| Start-up to the first `bestmove` of `go depth 1`, median of 10 | +91 ms (402 against 311) | at most +300 ms | pass | +114.5 ms |
| Peak working set at depth 13, one thread, median of 3 | +53.3 MiB (222.3 against 169.0) | at most 32 MB (30.52 MiB) | **fail** | +104.4 MiB (275.2 against 170.8) |

Also reported:

- **Time to depth 13 against C (revision 5's condition for keeping V8):** the median of the seven paired ratios is 0.984, range 0.966 to 0.997. The limit is 1.05.
- **The 30-second series (three rounds, median working set from 10 to 30 seconds):**
  - V8: Classical 156.5, network 212.2 MiB;
  - C: Classical 156.0, network 235.1 MiB.

  The extra memory persists for the whole search, so excluding the start-up peak would not change the verdict.

## The remaining trade-off, and the budget

Revision 5's narrow-fail band ends at 45.78 MiB, so the measured 53.3 MiB permits no further change. Its options are now:

1. **Keep V8 and keep the rule.** Empyrean I stays blocked on memory until a different output layer or JVM approach closes about 23 MiB more. No such approach is supported by the profiles so far:
   - the allocation-free layers cost 1.5 to 2.15 times in time to depth;
   - every vector layer allocates before C2 compiles it.
2. **Keep V8 and revisit the budget.** The cost is about 53 MiB of peak working set (+32 percent on Classical's 169 MiB) and about 56 MiB sustained, at Hash 64 and one thread. The earlier memory investigation, on C, found private bytes and the committed heap equal for both evaluators: the difference was heap pages touched within the heap the JVM already reserves, bounded by its heap limit. That attribution was not repeated for V8.

For scale:
- The engine's default Hash of 64 MB is itself larger than this difference. A user who raises Hash to 256 MB adds about 192 MB.
- No deployment file in the repository sets a memory ceiling: the Dockerfile runs the REST wrapper with the JVM's defaults, and the UCI engine is launched by its host program.
- The qualification plan states the 32 MB limit without a deployment requirement behind it.

**Recommendation, separate from the findings:** derive the budget from a stated deployment requirement, such as the smallest host or container Vex should support at its default settings, rather than from this measurement. If no such requirement exists, an absolute +32 MB limit is stricter than anything the repository's deployments need, and +53 MiB would be a proportionate cost for an evaluator measured at +312 Elo against Classical in self-play. Nothing is changed here: the rule stays as registered and its result is a fail.

## Independent review

One Codex review of `e178d26f` (`gpt-6.2-sol`, medium effort, confirmed from the Codex session record), read-only, made four findings.

- **Half-width shape on non-standard SVE lengths, high.** Accepted and fixed in `e5db07c7`. `VectorShape.forBitSize(preferred / 2)` has no result for a 384-bit preferred shape (class initialization would fail). For other lengths a mismatched half would skip lanes. The x86 host this was measured on uses the 256-bit shape, where the species is unchanged.
- **Allocation before C2 compiles the kernel, medium.** Measured, not removable in this kernel; it is the subject of M2 and M3. Compiled, the kernel allocates nothing.
- **Tests that call the vector kernel on shapes production never uses, low.** Fixed in `e5db07c7`: those tests now assume the kernel is in use.
- **The evaluator's snapshot of the output weights, low, plausible.** Not changed. The network's arrays are read-only after loading, and no caller mutates them.

After the fix, the full build, parity, accumulator checks and bench counts were repeated on `e5db07c7`, with the results above.

## Records

In `2026-12-19-empyrean-1-v8-full-engine-data/`:

- `commits.txt` and `v8-e5db07c7.diff`: the change against `0a1abb9d`.
- `m1/`: test totals for both heads, parity scores for both heads, accumulator check outputs.
- `m2/`: the per-call repeat and its summary.
- `m3/`: run outputs (`gate/`, `nnue/`, `v8-vs-c/`, start-up and memory JSON, `series.json`), the runner and variant files, `gate-verdict.json` from `tools/bench_gate.py`, and the console log.
- `SHA256SUMS`.
