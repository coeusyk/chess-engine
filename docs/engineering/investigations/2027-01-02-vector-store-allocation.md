# Memory of `h512_s8_a` with four threads: a compiler limit, and what it costs

Investigated on 2027-01-02, after `h512_s8_a` had missed a memory ceiling of Phase 26 (#653). Every run described here is **diagnostic**. None of them is qualification evidence, and the recorded failure of 2027-01-01 stands as it is. A run is called affected when it still allocates more than 500 MiB per second after the first two seconds. The highest unaffected run had 318 and the lowest affected one 3,169, so the exact cut plays no part.

## Answer

- **Cause.** After some starts with several threads, the compiled accumulator update creates two heap objects for every vector it stores, and it does so for the rest of the process. HotSpot compiles it that way once the failed class checks that it adds up during one compilation reach a limit of 100 (`PerMethodTrapLimit`). With the limit raised, 0 of 24 runs with several threads had this behaviour, against 18 of 24 at the default.
- **The 516 MiB were real pages, filled with garbage.** They were neither live data nor a leak, and the measurement was right. The live objects take about 100 MiB with four threads for `h512_s8_a` and for Empyrean I alike.
- **It is a defect with a practical cost.** An affected process allocates 4 to 17 GiB per second (medians of the series). With eight threads its main thread searches 30 to 47 percent fewer nodes per second with `h512_s8_a` and 11 to 36 percent fewer with Empyrean I, depending on the series. The peak goes to about 1.2 GiB with eight threads, and to 1.8 in a game.
- **Empyrean I has it too.** It is the default on `develop`. It was affected in 16 of 22 long runs with eight threads, and on 256-bit vectors in 2 of 16 runs with four. One thread was never affected, so the recorded matches with one thread are not touched by it.
- **A small correction removes it.** When the accumulator kernels state the exact vector class after every operation, C2 knows it at the next one, whatever the sum is. None of 56 runs with several threads was affected, and none of 32 with the limit lowered to 20, where the unchanged kernels were affected in 23 of 32. Scores and node counts are identical.
- **The correction does not make long games small.** It removes the lasting allocation and the lost speed. With eight threads a game still peaks at 0.9 to 1.2 GiB with either network, because the collector lets the heap grow and keeps it. That is retention without a measured cost in speed, and it occurs with both networks.

## What was measured on 2027-01-01, and what the number means

The registered session read `PeakWorkingSet64` of a fresh process at the `bestmove` of `go depth 13`, about one second after its start. That is the largest number of resident pages that Windows has counted for the process. It contains the live objects, garbage that has not been collected yet, and the JVM itself. It says nothing about which of them it was, and no heap log was recorded.

The raw records already showed two groups. The valid session had 315, 320, 347, 516 and 352 MiB with four threads. The void session before it had 511, 326, 513, 507 and 301. So 4 of 10 runs were near 510 MiB, and the 516 was no outlier. The pages were still resident at `bestmove`. The committed memory was 650 to 670 MiB for every evaluator, Classical included, because the JVM commits a first heap of 500 MiB on this host, which is 1/64 of its memory.

## Where the memory goes

20 rounds per row, fresh processes, v0.10.0, the scenario of the registered session. MiB, median (smallest to largest).

| Configuration | Threads | Peak working set | Garbage of the whole run | Live after the last collection |
|---|---:|---:|---:|---:|
| Classical | 4 | 207 (188 to 210) | 107 | 79 |
| Empyrean I | 1 | 246 (240 to 273) | 195 | 77 |
| Empyrean I | 4 | 273 (267 to 358) | 270 | 99 |
| Empyrean I | 8 | 773 (362 to 1,281) | 766 | 130 |
| `h512_s8_a` | 1 | 253 (244 to 256) | 220 | 78 |
| `h512_s8_a` | 4 | 325 (292 to 514) | 321 | 102 |
| `h512_s8_a` | 8 | 1,214 (865 to 1,321) | 2,038 | 137 |
| `h512_s8_a` without the vector module | 4 | 213 (210 to 223) | 120 | 93 |
| `h512_s8_a` with one output head | 4 | 319 (294 to 514) | 324 | 104 |
| Empyrean I padded to 512 neurons with zero weights | 4 | 353 (299 to 516) | 346 | 102 |

- **Live objects** are mostly the hash table of 64 MiB. Network and accumulators are 11 MiB for `h512_s8_a` with four threads and 7.5 for Empyrean I.
- **The JVM itself** (compiled code, class data, compiler memory, collector structures, stacks) is about 105 MiB. Over 220 runs with one to four threads the peak was 105 MiB plus 1.03 times the largest heap use (R squared 0.988).
- **The rest is garbage.** After three or four collections G1 lets the young generation grow to about 296 MiB on this heap. A process that keeps allocating fills it, and 100 live + 296 garbage + 110 JVM is the group at 510 MiB. With eight threads the heap grows past its first 500 MiB, and the working set then exceeds the largest heap use by more than 105 MiB, because pages of an earlier, larger heap stay resident.
- **A longer process with four threads reaches about 500 MiB in any case.** In a game of twelve searches of one second with four threads, unaffected processes peaked at 497 to 507 MiB with `h512_s8_a` and at 484 to 493 with Empyrean I. Their garbage fills the 296 MiB more slowly, and the collector has no reason to start earlier. With eight threads two unaffected games of Empyrean I even peaked at 849 and 928. That part is retention without a cost in speed. It also means that the registered scenario, which ends after one second, does not show the memory of a game for any evaluator.

The JVM's own account (`NativeMemoryTracking`) for one run with four threads gives 652 MiB committed for `h512_s8_a` and 649 for Empyrean I: 500 heap, 70 collector, about 41 compiler arenas, 13 shared classes, 11 compiled code, 8 class data and below 2 for all thread stacks. Nothing in it follows the network.

Width, threads and the vector module decide how much is allocated. The output heads and the weights play no part: the padded Empyrean I searches the tree of Empyrean I and behaves like `h512_s8_a`.

## Why some runs never stop allocating

All runs allocate while the code is still interpreted or compiled by C1, because the Vector API then works with real objects. December's study measured that for one thread. What is new here is a second mode, in which the allocation goes on after the last compilation. Eight runs of `h512_s8_a` with four threads were recorded with the JVM's flight recorder, and five of them were affected. After the first second 8 to 15 GiB were allocated in these five, and all but 0.1 to 0.2 GiB at one place: the last addition of `copySubAdd` inside `applyFusedMoveDelta`, the accumulator update for a quiet move. Its result is the vector that the next line stores.

The compiler's own logs explain it, step by step:

1. The methods of the Vector API are shared by every vector class and every operation. Their compiled code first assumes the one class it has seen. When another one arrives, the class check fails, the compiled code is abandoned, and HotSpot counts the failure for that method. Several threads can fail at the same check before new code is ready.
2. Two paths in them collect failures here. The load path (`ShortVector.fromArray` and the methods below it) sees two vector widths, because the accumulator kernels use full-width vectors and the output kernels half-width ones. The arithmetic path (`lanewise`, `opKind`) collects some even with one width.
3. When C2 compiles `applyFusedMoveDelta`, it adds up those counts for every method that it inlines, and once per inlined copy. The load path is inlined 14 times there and the arithmetic path 10 times. Seven failures in the load path make 98, and eight make 112.
4. At 100 and above, C2 no longer relies on a check that abandons the code. It emits an ordinary virtual call beside the fast path. After that point it no longer knows the exact class of the result.
5. `ShortVector.intoArray` needs that class to become one store instruction. Without it the kernel builds the vector object and its array on the heap, for every vector stored.

The steps were checked separately:

- **The sum decides at every call.** The compiler's logs of 114 runs contain 1,448 calls in `applyFusedMoveDelta` for which the profile knows one class. Below a sum of 100, C2 kept the check in all 894. From 100 on, it emitted the virtual call in all 554. The highest sum with a check was 96, and the lowest with a virtual call 102.
- **It separates the runs.** Of 15 logged runs with four threads, the four affected ones stood at 112. The others stood between 0 and 98.
- **The sum is explained.** 14 times the failures of the load path plus 10 times those of the arithmetic path give the sum in the log exactly in 107 of the 114 runs. The seven others belong to two arms that ran kernels or stores before the engine started.
- **The source agrees.** In OpenJDK 21 `parse1.cpp` adds the counts of each parsed method, `compile.cpp` compares the sum with the limit, and `doCall.cpp` chooses between the trap and the virtual call. An earlier failure at the same place or too many recompilations lead to the same choice there. The sharp border at 100 and the next test show that the sum is what decides here.
- **The limit is the switch.** Searches of four seconds, 8 runs per row:

| Configuration | `PerMethodTrapLimit` | Affected runs | Peak, median (largest) |
|---|---:|---:|---:|
| `h512_s8_a`, 8 threads | 100, the default | 7 of 8 | 1,037 (1,275) |
| | 100,000 | 0 of 8 | 456 (503) |
| `h512_s8_a`, 4 threads | 100, the default | 5 of 8 | 512 (940) |
| | 100,000 | 0 of 8 | 338 (373) |
| | 20 | 8 of 8 | 926 (971) |
| Empyrean I, 8 threads | 100, the default | 6 of 8 | 906 (949) |
| | 100,000 | 0 of 8 | 413 (471) |
| `h512_s8_a`, 1 thread | 100 and 100,000 | 0 of 16 | 255 (258) |

A low limit alone is not enough. With 20, Empyrean I with four threads was affected in 0 of 8 runs, and its sum was 0 in all 15 logged runs. The option also governs other kinds of checks, so this test alone does not single out the class checks. The logs do.

The loss of a vector's class is a known weak point of the Vector API. OpenJDK engineers described a related case in 2021 and advised to stay with one width per element type. Here that is not a sufficient cure, because the arithmetic path fails with one width too ([report](https://mail.openjdk.org/pipermail/panama-dev/2021-March/012548.html), [analysis](https://mail.openjdk.org/pipermail/panama-dev/2021-March/012772.html)). No report of the accumulated limit as the trigger was found in a short search.

Why the width of the network matters is only partly explained. A wider network spends longer in each kernel, which gives more threads time to fail at the same check. That fits the counts and was not tested by itself.

## What it costs

Searches of 12 seconds from the start position, 10 runs per row. The speed is that of the main thread, which is the only one that Vex reports. The host runs faster in some sessions than in others, so speeds are compared only inside one table.

| Configuration | Affected | Garbage per second after 2 s, unaffected / affected | Main thread, nodes per second, unaffected / affected | Peak, median (largest) |
|---|---:|---:|---:|---:|
| `h512_s8_a`, 1 thread | 0 of 10 | 6 MiB | 498,000 | 252 (259) |
| `h512_s8_a`, 4 threads | 0 of 10 | 18 MiB | 361,000 | 357 (408) |
| `h512_s8_a`, 8 threads | 7 of 10 | 36 MiB / 12.2 GiB | 403,000 / 214,000 | 1,216 (1,292) |
| Empyrean I, 1 thread | 0 of 10 | 4 MiB | 547,000 | 243 (270) |
| Empyrean I, 4 threads | 0 of 10 | 15 MiB | 402,000 | 321 (335) |
| Empyrean I, 8 threads | 6 of 10 | 31 MiB / 6.5 GiB | 440,000 / 290,000 | 910 (1,004) |
| Padded Empyrean I, 4 threads | 4 of 10 | 15 MiB / 5.0 GiB | 360,000 / 280,000 | 352 (963) |
| Padded Empyrean I, 8 threads | 10 of 10 | none / 11.4 GiB | none / 207,000 | 1,272 (1,320) |
| Classical, 4 threads | 0 of 10 | 8 MiB | 370,000 | 212 (219) |

The mode is decided in the first second and then stays. Collections are short (about 127 ms in total over 10 seconds), so the time is lost in filling memory and not in pauses. The share of affected starts varies between series. `h512_s8_a` with four threads was affected in none of these ten runs, in 3 and 2 of 6 in two later long series, and in 0, 3 and 5 of 8 in three shorter ones. No single rate should be quoted.

The other conditions:

- **256-bit vectors** (`UseAVX=2`, the case of most desktop processors): `h512_s8_a` 10 of 16 with four threads and 14 of 16 with eight, Empyrean I 2 of 16 and 13 of 16.
- **Four logical processors:** no affected run in 48.
- **Six processes at once with one thread each,** as in a match: no affected run in 96.
- **Java 25:** no affected run in 48, with up to eight threads. The reason was not looked for. Vex is qualified on Java 21, and this is no qualification of Java 25.
- **A game of twelve searches in one process:** the mode of the first second stayed for the whole game, and no process that started well changed later. `h512_s8_a` was affected in 3 of 6 games with four threads (peaks of 927 to 966 MiB) and in 6 of 6 with eight (1.5 to 1.8 GiB). Empyrean I was affected in 0 of 6 and 4 of 6. After 20 idle seconds the working set was within 60 MiB of the peak.
- **Host memory:** the first heap follows it, and so does the peak of an affected run. With the JVM told that the host has 64 GiB, one run reached 806 MiB in the scenario of the registered session.

## Remedies

| Remedy | Result | Assessment |
|---|---|---|
| **State the exact class after every operation of the accumulator kernels** | 0 of 56 affected with several threads at the default limit. With a limit of 20 none of 32, where the unchanged kernels have 23 of 32. None of 12 with one thread and a limit of 0, where the unchanged kernels are affected in 12 of 12 | **recommended** |
| State it only at the five vector stores | 0 of 68 affected at the default limit, against 34 of 68 unchanged. With a limit of 20 still 2 of 32, and with a limit of 0 all 12 | not enough: the class can also be lost between two operations |
| Run the kernels (in either order) on one thread before the others start | 0 of 78 affected with several threads. Peak with eight threads 304 MiB in the scenario of the registered session, against 1,028 | works, costs start-up time, and depends on timing. The lower peak makes it a possible addition |
| Use full-width vectors everywhere | 1 of 44 affected with several threads, because the arithmetic path still reached sums of 70 to 90. More garbage while the code warms up: peak 526 MiB against 341 with four threads | rejected |
| `-XX:PerMethodTrapLimit=100000` | 0 of 24 affected | no fix, because a jar cannot carry it and it changes every compilation. A stopgap for the released v0.10.0, whose vector module needs an option on the command line anyway |
| Java 25 | 0 of 48 affected | a change of the supported Java version is a decision of its own |
| `-Xmx256m`, a smaller young generation, SerialGC | with eight threads the median peak falls to 352, 557 and 392 MiB, and the garbage stays | rejected, treats the number |
| Scalar kernels | no vector objects | rejected in December: 1.50 and 2.15 times slower |
| Leave it | | rejected: the default evaluator loses 11 to 36 percent of its speed in affected runs with eight threads |

The recommended change is one constant and three small methods in `NnueAccumulatorVectorOps`, through which the five accumulator kernels load, add and subtract:

```java
private static final Class<? extends ShortVector> FULL = ShortVector.zero(SPECIES).getClass();

private static ShortVector load(short[] a, int i)                 { return FULL.cast(ShortVector.fromArray(SPECIES, a, i)); }
private static ShortVector plus(ShortVector a, ShortVector b)     { return FULL.cast(a.add(b)); }
private static ShortVector minus(ShortVector a, ShortVector b)    { return FULL.cast(a.sub(b)); }
```

A cast changes no value, so scores and trees are the same by construction. All vectors of one species have one class, so the cast cannot fail, whatever the width of the host. The JDK still checks classes inside `fromArray`, and its failures still add up. They no longer matter: in 24 logged runs of the corrected kernels with eight threads the sum went up to 294, without one virtual call.

The output kernels are left as they are. They store no vector, and none of the runs of the corrected accumulator kernels showed a remaining allocation in them. The same casts there gave no further change in 12 runs with one thread and a limit of 0, which is the only test that was made of them.

Searches of 12 seconds, 6 runs per row, all arms in one rotating order:

| Configuration | Kernels | Affected | Main thread, nodes per second, unaffected / affected | Peak, median (largest) |
|---|---|---:|---:|---:|
| `h512_s8_a`, 4 threads | unchanged | 2 of 6 | 468,500 / 338,600 | 359 (1,002) |
| | corrected | 0 of 6 | 466,000 | 332 (350) |
| `h512_s8_a`, 8 threads | unchanged | 5 of 6 | 442,000 (one run) / 273,300 | 1,273 (1,311) |
| | corrected | 0 of 6 | 414,800 | 536 (586) |
| Empyrean I, 4 threads | unchanged | 0 of 6 | 518,100 | 319 (334) |
| | corrected | 0 of 6 | 511,800 | 308 (332) |
| Empyrean I, 8 threads | unchanged | 6 of 6 | none / 378,700 | 921 (970) |
| | corrected | 0 of 6 | 458,400 | 512 (571) |

At one thread the change costs nothing that could be measured. Twelve pairs of the 31 positions at depth 13 gave a median time ratio of 1.007 with `h512_s8_a` (0.983 to 1.034) and 0.998 with Empyrean I (0.979 to 1.032). Every run had the same number of nodes, 3,946,945 and 4,010,286. The five kernels equal the scalar reference in 200,000 random comparisons at each of 512, 256, 128 and 64 bits. The corrected runs with eight threads are below the single unaffected run of `h512_s8_a` in this table and level with the unaffected ones of the earlier long series (417,400 against 415,100 for the variant that casts at the stores), so a small cost there is neither shown nor excluded.

**With 256-bit vectors** (8 runs per row, four seconds each) no run of the corrected kernels was affected, 0 of 32. The unchanged kernels beside them had 18 of 32.

**In the game of twelve searches** no process of the corrected kernels was affected, 0 of 24, and none allocated more than 0.7 GiB in any search after the first. The peaks were 499 to 517 MiB with `h512_s8_a` and 491 to 496 with Empyrean I with four threads, and 1,119 to 1,177 and 856 to 957 with eight. For comparison, unaffected processes of the unchanged kernels reached 497 to 507, 484 to 493, and with Empyrean I and eight threads 849 and 928. What remains is the heap that G1 has grown during the first searches and does not give back. If the memory of long games is to be bounded, that is a question of how Vex is started (`-Xmx`, which also has to leave room for the hash table), for every evaluator alike.

**In the scenario of the registered session** (fresh process, `go depth 13`, 20 runs per row) the peaks were:

| Configuration | Unchanged, median (largest) | Above 368 MiB | Corrected, median (largest) | Above 368 MiB |
|---|---:|---:|---:|---:|
| `h512_s8_a`, 4 threads | 305 (512) | 6 of 20 | 296 (323) | 0 of 20 |
| Empyrean I, 4 threads | 272 (299) | 0 of 20 | 270 (277) | 0 of 20 |
| `h512_s8_a`, 8 threads | 1,058 (1,295) | no limit registered | 413 (470) | no limit registered |
| Empyrean I, 8 threads | 769 (909) | no limit registered | 379 (410) | no limit registered |

This shows that the registered limit is within reach. It does not show that `h512_s8_a` meets it, which only a fresh registration can.

## What was disproved on the way

- **One outlier or a faulty measurement:** the void session has the same two groups, and the heap logs of new runs account for the pages.
- **Larger live data of the wider network:** 102 against 99 MiB.
- **The eight output heads, or the trained weights:** the network with one head and the padded Empyrean I behave alike.
- **Harmless retention by the collector:** true for the group near 320 MiB. In the group near 510 the allocation goes on.
- **Two vector classes in the type profile of `intoArray` are enough to cause it.** They appear in the affected compilations with four threads, and this looked like the cause. Storing both widths before the search should then have forced the mode, and it prevented it (0 of 8 against 7 of 8 with eight threads). The profile is only consulted once the class is lost. The step that loses it came out of this failed prediction.
- **Naming the class at the stores is enough.** It looked complete through 148 runs at the default limit. Only the test that lowers the limit showed that it makes the defect rarer and does not remove it.
- **Mixed widths are the only source of failed checks.** A draft of this study said so. Both reviewers objected, and the logs of the variant with one width showed the arithmetic path.
- **A first count of the failed class checks found none.** The script looked for the method name on the wrong line of the log. The corrected count is the one above.

## Regression test

`-XX:PerMethodTrapLimit=0` makes the defect certain with one thread: the unchanged kernels were affected in 12 of 12 runs, and the corrected ones in 0 of 12. A test that starts Java with this option and measures the bytes that a thread allocates can therefore guard the correction. Everything runs 12 to 16 percent slower with the option, so it is no setting for a speed comparison.

## Limits

- One host (Ryzen 7 7700X, Windows, Java 21.0.10), one start position for most runs, and 6 to 20 runs per row. The mechanism is established there. The share of affected starts on other machines is unknown.
- The correction was tested as a class placed in front of the released jar. It is not in the engine, and no game was played with it.
- The lost speed was measured as nodes per second of the main thread. What it costs in playing strength was not measured.

## Evidence

[The data folder](2027-01-02-vector-store-allocation-data/) has the sampler, the definition of every experiment, the sources of the diagnostic classes, the analysis scripts and the results. Compiler logs (about 1 GB) and flight recordings are not kept. The extracts that the numbers above come from are.

Two independent reviewers, Opus 5.6 and Gemini Helium, read the study and recomputed its numbers from the archive. Both found the cause supported and the correction right, and both asked for corrections of the text, which are included.
