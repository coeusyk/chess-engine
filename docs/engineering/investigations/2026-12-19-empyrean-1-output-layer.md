# Empyrean I: can the output layer keep its speed without the allocation?

Date: 2026-12-19. Plan: revision 4 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`, workstream A, committed (`a939b8b5`, variants added in `40c90123` and `830c7451`) before the screen ran. Tracking: #535.

## Summary

The memory investigation traced most of the network path's extra peak memory to the vector output layer `NnueAccumulatorVectorOps.dotCrelu`, which creates heap garbage until C2 compiles it with the vector intrinsics. Workstream A looked for a kernel that keeps the vector kernel's speed without that garbage. Under the preregistered screen, no design does.

- **Plain Java kernels** allocate nothing, but cost 8.9 to 12.9 times the vector kernel per call on JDK 21. C2 vectorizes little of them: switching its auto-vectorizer off makes the best one (V6) only 30 percent slower.
- **Vector API kernels** are exact and as fast or faster, but every one allocates tens of MiB before C2 compiles it. Fewer temporaries (V5) cut the garbage of the first 100,000 calls by about 60 percent and run 12 to 19 percent faster. A smaller compile unit (V8) cuts it by about 75 percent at the same speed. Neither comes near the screen's 1 MiB.
- By the plan's stopping rule, A stops here. No kernel went to the full-engine screen, no engine code changed, and no native run was made.
- The screen's 1 MiB bar was a proxy chosen before the runs. The acceptance rule itself is step 4's peak memory limit (32 MB, read as 30.52 MiB). Whether V8 or V5 would meet that limit in the full engine is untested. Testing it would need an amendment to the screen, which is the owner's decision and not one to take after seeing these results.

## A1: what the JIT does with the current kernel

A network bench (`--bench 13`) with `-XX:+PrintCompilation` (`a1-compilation-events.txt`):

- `dotCrelu` is interpreted until C1 compiles it at 468 ms, runs as C1 code until C2 replaces it at 522 ms, and stays at C2 afterwards.
- Its helper `product` is compiled by C2 on its own first, at 483 ms. The accumulator kernels follow the same path (C1 at about 450 ms, C2 at about 505 ms).

`-XX:+PrintInlining` (`a1-convert-inlining.txt`, line numbers of the full log): `VectorSupport::convert`, the widening from `short` to `int` lanes, fails to inline as an intrinsic four times in an early compilation. A later compilation shows it in place as an intrinsic. The log interleaves several compiler threads, so which compilation each line belongs to is inferred, not read. The pattern fits a standalone compile of `product`, whose argument's exact vector class is unknown, so the intrinsic cannot apply.

Every call before C2's code is installed allocates, whether it runs in the interpreter, in C1 code or through a failed intrinsic. No disassembler is installed, so the generated code was not read. The speed measurements below stand in for it.

## A2: the screen

`OutputLayerBench.java`, compiled into the engine's package against the production head `0a1abb9d`, runs one variant per fresh JVM (`run.sh`, 3 JVMs per variant, order rotating). Inputs are the real accumulators of 2,000 positions (rows 20,001 to 22,000 of the qualification's position pool, side to move's view), plus three synthetic extremes. Every variant was compared with `NnueEvaluator.dotCreluScalar` on all of them.

The network has width 256, QA 255, and output weights within -127 to 127, so `dotFitsInt` holds and an `int` sum is exact. The host is WSL, OpenJDK 21.0.13, preferred vector species 512 bits.

| Variant | Design | Mismatches | MiB allocated over the first 100,000 calls (3 JVMs) | Steady ns per call (median) | Ratio to V0 |
|---|---|---|---|---|---|
| V0 | current vector kernel | 0 | 124.9, 130.6, 149.6 | 33.5 | 1.00 |
| V1 | `long` reference loop | 0 | 0, 0, 0 | 431.5 | 12.87 |
| V2 | `int` loop, clamp inline | 0 | 0, 0, 0 | 404.4 | 12.07 |
| V3 | clamp into a `short[]` buffer, then `int` dot | 0 | 0, 0, 0 | 423.8 | 12.64 |
| V4 | V3 in the paired multiply-add form | 0 | 0, 0, 0 | 382.7 | 11.42 |
| V5 | vector, half-width activations widened once, weights widened at load | 0 | 48.3, 57.1, 62.8 | 29.6 | 0.88 |
| V6 | clamp into an `int[]` buffer, all-`int` dot with `int` weights | 0 | 0, 0, 0 | 297.2 | 8.87 |
| V7 | V6 fused into one loop | 0 | 0, 0, 0 | 350.0 | 10.44 |

A second session (`screen-v0-v5-v8.txt`), with V0 and V5 run again as references:

| Variant | Design | Mismatches | MiB over the first 100,000 calls | Steady ns per call | Ratio to V0 |
|---|---|---|---|---|---|
| V0 | current vector kernel | 0 | 126.4, 142.3, 152.3 | 35.4 | 1.00 |
| V5 | as above | 0 | 50.7, 57.7, 59.1 | 28.6 | 0.81 |
| V8 | V5 split into one small method per perspective returning an `int` | 0 | 33.2, 35.8, 37.1 | 34.3 | 0.97 |

No variant allocates anything once compiled (0 bytes over 7,000,000 steady calls in every run).

**Auto-vectorization diagnostic** (`superword-v6.txt`): V6 takes 302.9 ns per call by default and 393.7 ns with `-XX:-UseSuperWord`. C2 vectorizes part of the plain loops, probably the clamp, but not enough: the dot product stays essentially scalar.

**Screen rule** (preregistered): exact, at most 1 MiB over the first 100,000 calls, and at most 1.25 times V0's time per call. Every plain-Java variant fails the time condition by a factor of 7 or more. Every vector variant fails the allocation condition by a factor of 33 or more. No variant passes.

## What the results say about the design space

- **A Vector API kernel always pays for its garbage before C2 compiles it.** The garbage is about the number of calls made before C2's code is installed times the bytes each call allocates. Fewer temporary vectors per block lower the bytes per call (V5). A smaller method reaches C2 sooner and compiles faster (V8). Neither can make it zero: the interpreter and C1 do not apply the vector intrinsics.
- **A plain Java kernel stays allocation-free but is not vectorized by this JDK.** The best formulation is about 9 times slower per call. In the full engine, the plain `int` loop of the memory investigation already cost 1.50 times the time to depth.
- **Not tried:** a newer JDK whose auto-vectorizer handles the reduction (a deployment change, outside this workstream); native code through the foreign-function interface (a new subsystem); launch options (excluded, since a jar cannot set them).

## Remaining uncertainty and the open decision

- **The screens were not fully isolated from workstream B.** File times show B's searches writing every minute from 16:57 to 17:08 (UTC), across the second session (V0, V5, V8, finished 17:00:59) and the UseSuperWord diagnostic (17:01). B reports it never saw `timing.lock` when it checked, and A's runner only waited for B's lock at its start. Allocation before C2 depends on how fast the compiler threads run, so contention can move both columns. The decision does not rest on it: V0 in the second session matches V0 in the first (126 to 152 MiB against 125 to 150, 35.4 ns against 33.5), every comparison is within one session, and the screen fails by factors of 7 (time) and 33 (allocation).
- The screen measures the kernel's own allocation, not the engine's peak working set. The memory investigation showed the relation is not linear: G1 enlarges the young generation in response to garbage. So V8's 75 percent cut in garbage gives no reliable estimate of its effect on the step 4 peak.
- The full-engine effect of V5's and V8's speed (a kernel 3 to 19 percent faster) was not measured either.
- The open decision is the owner's: whether to amend the screen so that V8 (and possibly V5) goes through the full-engine screen and the native memory diagnostic, judged by the unchanged acceptance rule. The other options from #535 stand: keep the vector kernel and decide on the rule, or accept an allocation-free kernel at about 1.5 times the time to depth.

## Records

In `2026-12-19-empyrean-1-output-layer-data/`:

- `OutputLayerBench.java`, `run.sh`: the harness and the runner (fresh JVM per variant, timing lock, waits for the other workstream's lock).
- `screen-v0-v7.txt`, `screen-v0-v5-v8.txt`, `superword-v6.txt`: one line per JVM.
- `summarize_screen.py` and `summary.txt`: the tables above.
- `a1-compilation-events.txt` and `a1-convert-inlining.txt`: the A1 extracts.
- `SHA256SUMS`.
