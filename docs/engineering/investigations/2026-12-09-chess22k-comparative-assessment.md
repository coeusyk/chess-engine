# Comparative source assessment of Vex 0.8.0 and chess22k 1.14, with corrections (2026-12-09)

Refs #397 (Parallax). An external read-only source comparison ("Neon") of the 0.8.0 release candidate and chess22k 1.14 was checked against the code and against the measurements below. Its text, with local paths removed, is kept next to this note as `2026-12-09-chess22k-comparative-assessment-data/assessment.txt`. This note records which of its claims hold. It does not repeat the assessment.

## What was observed

In the 15 s per move games of `c2ea26d` against chess22k 1.14 (one thread, Hash 256), Vex reported depth 18 to 22 and chess22k depth 22 to 31. These are each engine's own depth numbers. The two engines define depth, extensions and reductions differently, so the numbers are not comparable as a measure of search reach.

## Claims checked

| Claim | Status | Evidence |
|---|---|---|
| Vex counts a node after the TT, RFP, razoring and null-move exits and leaves quiescence out; chess22k counts every `doMove`, quiescence included, so raw NPS is not comparable | Confirmed, with a longer exit list | PR #473. On the 31-position bench at depth 13, Vex reports 4,439,253 nodes; the moves it makes in alpha-beta, singularity search and quiescence plus root moves are 19,500,605 (4.39 times), 4.47 times with null moves and 4.56 times with legality makes. |
| About 2.9 RFP exits per counted node | Refuted as worded | 2.889 is the sum of all early exits per counted node. RFP alone is 1.579 (7,010,248). |
| Vex runs at about 500k NPS | Not reproduced | Native records of recent builds show 427k to 514k. No new native measurement was taken. |
| Full legal generation, SEE on every capture and a sort happen before the TT move is searched | Confirmed | PR #474. 21.4 percent of generating nodes hold a TT move, always legal; the TT move cuts first at 58.2 percent of the eligible ones, which then skip 23.4 generated moves and 2.15 SEE calls each. Whether this saves time is not measured (native gate pending). |
| Pawn key rescanned per evaluation, three parallel pawn-table arrays, three `int[2]` per miss, connected-pawn count outside the cache | Confirmed | PR #471: 72 bytes per miss on develop, identical search signature after the change. Speed not measured. |
| No countermove heuristic | Confirmed | PR #476 (candidate). |
| No endgame scaling, `ATK_WEIGHT_QUEEN = 0`, rank-only passed pawns | True of 0.8.0 | Candidates #469 (scaling), #472 (queen attack weight) and #475 (blocked passers) exist and are not in 0.8.0. |
| "correctionHistory #461" | Wrong reference | #461 is a test of the 32 cp cap. Correction history predates it. |
| chess22k's depth lead is "primarily driven" by its LMR, null-move and futility settings | Not established | No controlled comparison exists. Node accounting, per-node cost, pruning and depth semantics all differ, and the observed depth numbers cannot be split between them from source reading. |
| Retuning or widening LMR, NMP and futility toward chess22k's values would close the gap | Hypothesis | It would need an SPSA run and an SPRT. Nothing here measures it. |
| Vex runs null-move pruning on PV nodes | Not checked | Left for the search work. |
| The RFP stalemate check repeats a check test | Not checked | The ray-guard attack-detection optimization it points to was measured and rejected before (Flux B2a) and is not rerun. |

## Not adopted

Copying chess22k's quiescence return of alpha when in check (it can miss mates), weakening SEE pin handling, and changing the atomic TT storage were not taken up. A quiescence TT probe remains a later candidate needing its own justification and measurement. An associative TT (bucket widths 1, 2 and 4, one implementation) was taken up as an isolated experiment, recorded in the next section.

## Associative bucket experiment, widths 1, 2 and 4: design, status and deferred validation (2026-12-10)

Refs #397. The experiment lives on branch `perf/tt-four-way-bucket` in its own worktree, based on develop at `407a1b4`. The branch name predates the decision to compare widths and is kept. It is an experiment: nothing here is merged, and no strength or speed claim is made. One implementation serves widths of 1, 2 and 4 slots per bucket at the same total number of entries. The width is chosen once per JVM (see the width configuration below), so one jar can be compared with itself at equal memory. At most one layout goes on to a strength test, and the layout is chosen before any production integration.

### Status

The implementation and its tests are written for all three widths. Nothing has been compiled or run: the host is occupied by the production SPSA of #480, and a Maven build or a JVM test run would compete for CPU with time-controlled games. The editor performed syntax checks only. Every command below is therefore pending, and every statement about behavior is a reading of the code until those commands have run.

A second read-only static review of the width-generic version found no compile error, no width 1 equivalence defect apart from the zero key, no `hashfull` bound error and no wrong hand-traced expectation. It found three real problems, all corrected. The width property was read with `Integer.getInteger`, which returns the default for an unparseable value, so `-Dvex.tt.ways=w2` silently ran the default width under a variant labelled `w2`: the value is now compared as a string and anything but `1`, `2` or `4` fails at class initialization. The default width was 4, which changed the engine for any build without the flag and made step 3 below fail on pinned values by construction: the default is now 1, so a build without the flag is the direct-mapped table. The signature step named columns that `--bench` does not print (they come from `tools/ReleaseComparisonHarness.java`): step 5 now uses the harness. Smaller corrections: the test lists of steps 1 and 2 are replaced by whole module runs per width, and a store of the zero key no longer counts as a helper write.

A read-only static review of the first version (four slots only) found no compile or logic error in `store` and `probeData`, and two real problems. `hashfull()` stepped through the entries with a fixed stride, which at most table sizes visits only slot 0 (or slots 0 and 2) of each bucket; because a bucket fills from its lowest empty slot, a table that was not yet full read as much fuller than it was (about 632 per mille for a true 249 at Hash 16 with one entry per bucket). The sample now visits bucket `i * stride` at slot `i % ways`, and a test pins it. The review also noted that `SearchSwitchEffectTest` pins a node count and had been left out of the list of tests expected to shift. Both are corrected below.

### Why the direct-mapped table is a candidate for change

In `TranspositionTable.store` a different key always overwrites the slot it maps to. Depth preference applies only when the same key is stored again, so a depth 1 store evicts a depth 12 entry of another position. Table pressure is documented elsewhere in the repository: the 64 MB table of the horizon ablation reached `hashfull` 995 to 999 on the largest trees (2026-12-07-horizon-ablation-arms.md), the bench gate and the stage 6 tooling use Hash 16, and the phase 20 preregistration expects 4T to saturate 16 MB. The 15 s per move games against chess22k used Hash 256, where pressure is probably much lower. How often a fresh deeper entry is lost in the conditions that matter has not been measured, and the expected gain at low pressure is near zero, so a null strength result is a plausible outcome.

Associativity is the only change that retains both entries of a collision. A different replacement rule on a direct-mapped table would only decide which of the two is lost.

### What the candidate changes

- The entries are grouped into buckets of `ways` consecutive slots (1, 2 or 4). A key maps to one bucket with the same fold as before, masked to `entryCount / ways` buckets, and may live in any slot of it.
- The probe validates each slot on its own with the existing XOR check word and returns the matching entry of greatest depth, the lowest slot on a tie. It reads every slot of the bucket on every probe, hit or miss.
- A store of a key that is present follows the existing rule on the deepest matching slot only: replace when the new depth is at least the stored depth or the stored entry is stale (age of `AGE_THRESHOLD` or more), otherwise refuse and write nothing.
- A store of an absent key picks the victim in this order: the lowest empty slot, else the oldest stale slot (shallowest on a tie, then lowest index), else the fresh slot of smallest depth (oldest on a tie, then lowest index). The new entry is always written.
- The zero key has a defined behavior at every width (see the next subsection).
- Replacement counters (stores, empty fills, same-key updates and refusals, stale and fresh evictions, and fresh evictions of a deeper entry) are kept behind the same `enableStats()` flag as the probe counters. No eviction diagnostics existed before. They are read through `TranspositionTable.getReplacementStats()`.
- The same replacement policy applies at widths 2 and 4. At width 1 the only candidate slot is the slot of the key, so the policy reduces to the direct-mapped rule: a different key always overwrites, and a key that is present is replaced when it is stale or the new depth is at least the stored depth.
- `hashfull()` samples bucket `i * stride` at slot `i % ways`, with `stride = bucketCount / sampleSize`. The change keeps the sample unbiased once a bucket has more than one slot. At width 1 the samples are those of the direct-mapped table.

### The zero key

A Zobrist key of zero is improbable (about 2^-64 per position, and the keys here come from `Random(42)`) but not impossible, and nothing in the table relies on it being impossible. The rule is the same at every width: a position whose key is zero is never cached. `store` returns before any write, any counter and any eviction. `probeData` and `probe` return a miss for it, even if a slot has been written whose derived key is zero, and a probe of it is still counted as a probe when statistics are on. The search is unaffected apart from that one position getting no table service, because a miss is always a legal answer.

The reason is the layout. A slot is valid when its check word XOR its data word equals the key, and a never written slot reads as a derived key of zero. A stored zero key would therefore be indistinguishable from an empty slot, could never be found again, and would evict a live entry for nothing. An all-zero data word (depth 0, score 0, no move, exact bound, generation 0) is a different case and is an ordinary entry: only the derived key decides whether a slot is empty.

This is the one place where width 1 differs from the previous table, which wrote such a key into its slot where it could not be found. The difference cannot change a search signature unless a position of the search hashes to zero, and the equivalence test avoids the zero key by construction. `theZeroKeyIsNeverCachedAtAnyWidth` (all widths) and `theZeroKeyIsIgnoredAndEvictsNothing` (four slots, full bucket) pin the behavior.

### What stays the same

The entry format (a check word `key ^ data` and one data word, 16 bytes per entry), the `AtomicLongArray` storage and the write order, the public API apart from the added `getReplacementStats()` and its record, `clear`, the helper diagnostics, and the Hash contract: the entry count is `sizeMb` over 16 bytes rounded up to a power of two, capped at 2^24 entries, so Hash 100 still allocates 128 MiB and anything above 256 still gives 256 MiB. Mate-score storage (`scoreToTT`), the refusal to cut on a mate-range stored score (#287), the fifty-move guard (#259), the absence of a quiescence TT probe, pruning, and the volatile stores are not touched.

### Width configuration

The width is `TranspositionTable.WAYS`, a `static final int` read once from the JVM property `-Dvex.tt.ways` (exactly `1`, `2` or `4`, default 1 so that a build without the flag is the direct-mapped table; any other value, including an empty or unparseable one, fails at class initialization so that a mistyped flag cannot run a different layout unnoticed). The warm table driver prints the effective width in its CONFIG line and in every row. `ReleaseComparisonHarness` is not changed, because `tools/release-comparison.ps1` matches its CONFIG line exactly, and the reference jar has no width to print: a signature run records the width through its command line, which is stored beside the output. It is not a UCI option and not a field of the table. The existing `-Dvex.off` and `-Dvex.lmp` switches are the precedent for per-JVM experimental flags, and both `tools/native-bench-pairs.ps1` (`jvmArgs` per variant) and `tools/sprt.ps1` (`-NewJvmArgs`) can pass it, so the three widths are three variants of one jar.

One implementation serves every width: the loops of `probeData` and `store` are bounded by the package-private method `ways()`, and nothing is duplicated per width. `ways()` returns the constant `WAYS`. It is overridden only by the test classes in `TtWays`, which is how the tests run every width in one JVM. In production no subclass is loaded, so the JIT can resolve the call by class hierarchy analysis, inline it and fold the constant, which gives loops of a fixed trip count. That claim is a property of the JIT, not something the tests show. The check is the width 1 variant against the reference jar in the time to depth gate (below): it carries all of the scaffolding (the `ways()` call and the rank computation of a one-slot bucket) at the cost per node of the old table, and its node count must equal the reference exactly. If it sits at or above the warn line of the gate, the scaffolding is not free, and the widths are to be compared again on builds with the width written as a literal.

When a layout is chosen, the property, `ways()`, the other widths, `TtWays` and the generic parts of the tests are removed in the same change that integrates the layout.

### Provenance

Chess22k and Vex are both GPLv3, so adapting code from chess22k is permitted with attribution. No chess22k code was read or adapted for this implementation: the bucket, the replacement order and the counters are written for Vex's own entry format, publication protocol and generation scheme. If code from chess22k is adapted later, it is attributed in the header of the file and in the commit body.

### Concurrent writers

Publication is still two independent atomic writes into one slot, so the XOR check detects a mixed pairing of two stores but does not make two writers exclusive. Torn reads and the ABA sequence are handled per slot exactly as before. The new case is two threads storing the same absent key at once: each can see no matching slot, choose a different victim, and leave the key in two slots of the bucket. This is accepted because both copies are complete and individually validated. The probe resolves duplicates to the deepest copy (lowest slot on a tie), so the result does not depend on which writer placed which copy. A store refreshes the deepest copy only, so duplicates cannot multiply, and the shallower copy becomes an ordinary victim once it is the weakest fresh or stale slot. A single thread never creates a duplicate, and at width 1 there is one slot, so no duplicate can exist.

### Known costs and risks

- In a `long[]` the data starts 16 bytes into the array object. A width 1 entry (16 bytes) never straddles a cache line. A width 2 bucket (32 bytes) straddles a line for half of the buckets, and a width 4 bucket (64 bytes) generally spans two lines. No alignment workaround is attempted in this experiment, so the native time to depth gate is the decisive test of whether the extra scan costs more than the retained entries save.
- Every probe reads `2 * ways` longs where the old table read two.
- Keeping more entries alive can raise exposure to the history dependence of #287 even though that code path is untouched. The repetition contamination probe is part of the validation for this reason.
- The bench and regression signatures change by construction, because a table that retains different entries searches a different tree.

### Tests

Test helpers: `TtWays` makes a table of a given width through test-only subclasses, so every width runs in one JVM whatever `vex.tt.ways` is. `TtBuckets` reads and writes the raw array by bucket and slot, which lets a test build states the public API would not reach.

`TranspositionTableTest` (written against the width of the JVM): `differentKeyCanReplaceOnIndexCollision` asserted the old eviction and is replaced by `aCollidingKeyEvictsTheOldEntryOnlyWhenTheBucketHasOneSlot`, which asserts the old eviction at width 1 and survival of both keys otherwise. The invalid bound, torn read and ABA tests address slots through `TtBuckets` and force the same-slot overwrite by filling the other slots of the bucket (none at width 1) with deeper fresh entries, so the original torn-read and ABA scenarios are preserved in intent at every width, and at width 1 they are the original scenarios. The concurrent mismatch stress test is unchanged.

`TranspositionTableBucketTest`. Parameterized over widths 1, 2 and 4:

- capacity: entry counts for Hash 1, 2 and 3 equal the direct-mapped counts, the array holds two longs per entry, and the bucket count is a power of two
- a bucket keeps as many keys as it has slots, and one more evicts the shallowest
- `hashfull` reads exactly `1000 / ways` for a table with one key in every bucket, which a sample that visits only the first slots of the buckets would fail
- model based: three seeds of 30,000 random stores and generation steps over three buckets with nine keys each, compared after every step against an independent model of the policy (slot layout, probe results and counter totals)
- concurrency: six threads store and probe twelve contended keys in two buckets; every hit must carry the payload derived from its own key, and after the threads finish the probe must equal the deepest valid copy found by scanning the raw array

Not parameterized:

- one-way equivalence: a width 1 table and a transcription of the old direct-mapped table (kept in the test) receive the same 60,000 colliding stores and generation steps, then 300,000 spread stores. After each of the first steps the words of the slots in use and every probe are equal, and at the end every word of the arrays and the `hashfull` reading are equal
- width agreement: with one key per bucket all three widths give identical probe words, and with two keys per bucket widths 2 and 4 do, over 20,000 random steps each
- the width of a default table is the JVM constant
- the remaining hand-written scenarios are for four slots:
- empty slots fill before any eviction, and a new entry is written even when every resident is deeper
- stale slots go before fresh ones, oldest first, then shallowest; fresh victims go shallowest, then oldest, then lowest slot
- same key: in-place update with no duplicate and no effect on the other residents; the depth preference (refuse, equal replaces, deeper replaces, stale replaces) and a refused store leaves the bucket bytes unchanged
- zero key, parameterized over widths 1, 2 and 4: no write on an empty table, a probe misses and is still counted, a full bucket of the zero key's fold loses no resident, and a slot whose derived key is zero reads as empty and is not a hit for key 0
- zero key and data word, four slots: no write, no eviction, no counter; an all-zero data word is a real entry and an unwritten slot is not
- generation: an age of 200 is stale (the #266 case), and ages are right across the byte wrap in both directions
- duplicates forced through the raw array: deepest copy wins, lowest slot on a tie, a store refreshes only the deepest copy and refuses against it, and the shallow copy is later evicted as an ordinary victim
- replacement counters classify every store and sum to the store count; they are zero when stats are off and after `clear`

### Existing tests expected to change

These depend on node counts, expected moves or table contents. At widths 2 and 4 they are expected to shift because the table retains different entries, and they are to be updated only by the documented depth probe procedure (confirm that the new value is stale evaluation drift and not a defect), never by skipping them. At width 1 none of them is expected to change: a changed pinned value under `-Dvex.tt.ways=1` is a defect of the one-way equivalence and is investigated as such.

- `NodeCountRegressionTest` (pins depth 8 node counts at 16 MB), `SearchSwitchEffectTest` (pins 9,579 nodes, the third count of the previous test), `NodeAccountingTest`, `NodeAccountingSwitchTest`
- `NnueModeSearchRegressionTest`, `MateTtRepetitionRegressionTest`, `SearcherTest`, `PvNodeTtCutoffTest`
- the expected-move suites reached by the full reactor run
- the committed bench signature files (31 positions, depth 13, Hash 16), which are regenerated for the candidate and compared as a diagnostic only

### Validation commands, deferred until the host is free

Preconditions: #480 has finished or been stopped by the owner, the shared coordination lock is held, and the headroom checks of the qualified WSL2 setup or the native preflight pass. Nothing below is to run beside a match, and no two matches run at once.

The builds compared are the reference (develop at `407a1b4`) and the candidate jar run with `-Dvex.tt.ways=1`, `=2` and `=4`, called `w1`, `w2` and `w4` below. All of them hold the same number of entries, so every comparison is at equal memory.

1. Compile and the table tests from the worktree root. The bucket tests cover all widths through `TtWays` whatever the JVM width is. The glob also reaches the search level table tests (`TranspositionTableAgeTest`, `TranspositionTableScoreValidityTest`), which build a `Searcher`, so a failure of those at width 2 or 4 is a search shape effect and is handled as in step 2:
   - `mvn -pl engine-core test -Dtest='TranspositionTable*Test'`
2. Whole module run per width, instead of a hand picked list, because many search level tests build a `Searcher` or a table (`SingularSearchBoundSemanticsTest`, `SearcherPlyBoundsTest`, `StabilityScaleTest` and others besides the classes named below). At width 1 every pinned value must hold unchanged. At 2 and 4 the failures are collected and not edited yet; each is classified by the depth probe procedure as evaluation or search shape drift with the new value, or as a defect:
   - `mvn -pl engine-core test -Dvex.tt.ways=1`, then `=2`, then `=4`
   - Surefire is expected to forward the user property to the forked JVM. The first run confirms it: the `properties` of a generated `TEST-*.xml` report must list `vex.tt.ways` with the value given. If it does not, the run is invalid and the property is passed through `-DargLine` instead.
3. Full regression with the perft counts and the mirror symmetry test, over the engine-core and engine-tuner modules, at the default width (which is 1, so every pinned value must hold with no flag) and with the width given explicitly. The two runs agree, and together they are the broadest check that the one-way configuration is the old table:
   - `mvn -pl engine-core,engine-tuner -am test`
   - `mvn -pl engine-core,engine-tuner -am test -Dvex.tt.ways=1`
4. Jars, one per build, with the SHA-256 of each recorded: the reference built from develop at `407a1b4` and the candidate from the branch:
   - `mvn -pl engine-core,engine-uci -am package -DskipTests`
5. Search signature (31 positions, depth 13, Hash 16). `--bench` prints only per position `nodes=` and `depth=` and the totals. The signature columns (index, depth, move, score, nodes, qnodes, tt_hits, elapsed_ns and pv) come from `tools/ReleaseComparisonHarness.java`, which is how the committed `sig-*.tsv` files were made (see the MANIFEST.md of the 2026-12-07 direct static exchange evaluation data). The corpus file is the 31 FENs of the bench, in the order `BenchRunner` uses; the existing MANIFEST records how that file was produced. Each run is `java --add-modules jdk.incubator.vector -cp <jar> [-Dvex.tt.ways=<N>] tools/ReleaseComparisonHarness.java <corpus.txt> 13 16 > sig-<name>.tsv`, with the command line stored beside the output:
   - reference jar with no flag, and candidate jar with `-Dvex.tt.ways=1`: all 31 rows must be equal in every column but `elapsed_ns`. This is the one-way reproduction at the level of the search.
   - candidate jar with `-Dvex.tt.ways=2` and with `=4`: the rows are recorded. The totals of nodes (cost of the search to a fixed depth) and of `tt_hits` per node (how often the table cuts) are compared with `w1`.
6. Time to depth gate on native Windows, paired and order-rotated (this gate is native only), with the benchmark memory floor lowered as for earlier benchmark runs:
   - `tools/native-bench-pairs.ps1 -Variants <variants.json> -OutDir <empty dir> -Pairs 7 -Depth 13 -MinFreeMiB 4096`, with four variants in the file: the reference jar, and the candidate jar three times with `"jvmArgs": ["-Dvex.tt.ways=1"]`, `["-Dvex.tt.ways=2"]` and `["-Dvex.tt.ways=4"]`
   - `python tools/bench_gate.py <OutDir>/runs.json --reference <name> --candidate <name>` for the pairs reference against `w1` (the cost of the scaffolding: the node counts are equal, so `same_nodes` is true and the nodes per second ratio is a cost per node), reference against `w2`, reference against `w4`, `w1` against `w2` and `w1` against `w4`.
7. Repetition contamination probe on the reference and on each width, with the same arguments, compared column by column against the control columns that record warm-up noise:
   - `mvn -pl engine-core test -Dvex.tt.ways=<N> -Dtest=TtRepetitionContaminationProbe -Dprobe.run=true -Dprobe.hash=16`, then once more with `-Dprobe.hash=64`
8. Warm table diagnostics (see the next subsection).
9. Selection (see the rule after the diagnostics) and strength. No SPRT is authorized. If the owner later authorizes one, the exact `tools/sprt.ps1` command (`-New <candidate jar> -Old <reference jar> -Tag <tag>` with `-NewJvmArgs` carrying the selected width, the engine `Hash` option, the time control, the Elo bounds and the game cap, all frozen in a preregistration before the first game) is produced for native Windows and the run stops there. The game cap is not raised after the fact. Threads=1 runs may instead use `tools/sprt_linux.py` under the qualified WSL2 controls. Lazy SMP and thread scaling stay native only.

### Warm table driver (written, not run)

The comparison covers retention, eviction pressure, cutoff effectiveness, search cost and time to depth, at equal memory for the three widths. `tools/TtWarmTableDriver.java` produces the table level measurements. It reuses what exists: the source launcher convention and TSV output of `ReleaseComparisonHarness`, the `Searcher` with `setSharedTranspositionTable` and a table the driver created and called `enableStats()` on, the replacement counters of `getReplacementStats()`, the node accounting of `-Dvex.nodeAccounting=true`, the generation increment that `UciApplication` performs for every `go`, and the PGN replay of `tools/pgn_pipeline` through `tools/tt_fen_sequences.py`. It changes nothing in the engine and is not compiled or run yet.

Modes. `cold` gives every search a fresh table (the bench condition). `warm` keeps one table for a whole sequence of positions, advances the generation before each search, and optionally replays the sequence for several passes so that the table is full and aged; a new sequence starts with a cleared table. A sequence is one game's positions in order, taken from PGN games by `tt_fen_sequences.py`, which skips the opening plies. The searches are fixed depth, one thread, contempt 0, so the work is equal between builds except for what the table changes.

Per search it records: nodes and quiescence nodes (total search work), `tt_cutoffs` (`SearchResult.ttHits`, the depth qualified hits: the entry's depth and bound allowed the node to return), probes and hits of the table (any key match), `hashfull` after the search (live occupancy, fresh entries), the replacement counters (stores, empty fills, same key updates and refusals, stale evictions, fresh evictions, fresh evictions of a deeper entry), the node accounting counter of table cutoffs, and elapsed nanoseconds. The searcher resets the table counters when a search starts, so the counters are per search.

Limits of the instrument, stated before use:

- Move ordering hits are not counted exactly. The search takes the table move from any probe hit, and counting those uses would need a counter in `Searcher`, which this experiment does not touch. `hits - tt_cutoffs` is reported as the number of matches that gave a move or a bound without a cutoff. It is an upper bound on useful move ordering hits, not a measurement of them, and it is not used in the selection rule.
- Retention in the sense of "the same deep entry is still there later" is measured indirectly: through the hit and cutoff counts of the later searches of a sequence, and through fresh evictions of deeper entries. No scan of the table contents is made.
- The counters need `-Dvex.nodeAccounting=true` for `acct_tt_cuts`. That flag adds counters to the search, so a counter run and a timing run are separate runs, and the elapsed time of a counter run is not a time to depth result. Without the flag the other columns are the same.
- The reference build has no replacement counters, and `w1` stands in for it only after step 5 has shown that `w1` and the reference give equal signatures. A diagnostic only patch on the reference that counts at the same points (a different key over a non-empty slot; fresh when the age is below `AGE_THRESHOLD`; deeper when the stored depth exceeds the new depth) is the cross check, is not to be merged, and is kept with the evidence.

Commands (each is run once per width, with `-Dvex.tt.ways=<N>` before the launcher source file, and the command line is stored beside the output):

- sequences from committed PGNs, with the sha256 of each PGN file recorded: `python tools/tt_fen_sequences.py --pgn-dir docs/engineering/investigations/2026-11-27-manual-games/games --engine-jar <candidate jar> --out <dir>/fens.txt --min-ply 8 --max-ply 120 --max-games 20`
- warm: `java --add-modules jdk.incubator.vector -cp <jar> -Dvex.tt.ways=<N> -Dvex.nodeAccounting=true tools/TtWarmTableDriver.java <dir>/fens.txt warm <depth> <hash> 2 > <dir>/warm-w<N>-d<depth>-h<hash>.tsv` for depth 13 and 15 and Hash 16, 64 and 256
- cold control: the same with `cold` and one pass, at depth 13 and Hash 16, 64 and 256
- timing runs: the same commands without `-Dvex.nodeAccounting=true`, in the paired and order rotated manner of the gate, native Windows only for the time to depth results

The reference jar cannot run the driver as it stands (it has no replacement counters and no width); for the reference the signature harness of step 5 and the gate of step 6 are the comparison.

### Selection rule (preregistered, frozen before any measurement)

Nothing below is revised after the first measurement is taken. If a revision is needed, it is recorded as a new version of this section with the reason, before the affected runs are repeated, and runs taken under the earlier text keep their label.

The measurements are those of steps 3 to 8 above and the warm table driver, at equal memory for `w1`, `w2` and `w4` and for the reference. At most one width goes forward to a strength test.

Disqualifying conditions, any one of which drops a width:

- D1. A failure of the full regression at the width that is not a classified, expected shift (step 3 and 2), or a perft or mirror symmetry failure.
- D2. The gate verdict of the width against the reference is a fail (median time ratio above 1.05).
- D3. A rise over the reference of contamination probe results that differ from the cold search, beyond the warm-up noise of the control columns.
- D4. A hit rate or a cutoff share in the warm runs that is lower than that of `w1` at every Hash value tested, which would mean the retained entries are not used.

Preconditions of the comparison:

- P1. `w1` against the reference has equal signatures (step 5) and a gate at or below the warn line (1.03). If `w1` exceeds the warn line, the scaffolding costs time, and no width is chosen on these builds: the widths are measured again on builds with the width written as a literal before any choice.
- P2. The width property reached the JVM: the CONFIG line of the driver and the `properties` of the test reports show the intended value.

Evidence of benefit, considered together and not one at a time:

- E1. Retention and pressure, from the warm runs at Hash 16 and Hash 64: fresh evictions of a deeper entry per 1,000 stores are lower than at `w1`, and the cutoffs per probe and the hit rate in the later searches of a sequence (passes after the first) are not lower. A cold run at depth 13 and Hash 16 that does not reduce nodes against `w1` does not by itself count against a width, because a cold search of one position rarely fills the table.
- E2. Cost to a fixed depth: nodes to depth in the warm runs at depth 13 and 15, summed over the sequences, and the time to depth gate against `w1`, over the paired native runs at depth 13. A width whose warm node total is lower than at `w1` by more than the variation between passes of `w1` itself, with a time to depth ratio against `w1` at or below 1.00 at the median, shows a net gain. A width with fewer nodes and a time ratio between 1.00 and the warn line of 1.03 against `w1` shows retention that is bought with probe cost, and is a candidate only if E1 and E3 hold.
- E3. Probe overhead: nodes per second of the width against `w1` in the timing runs. A fall in nodes per second is acceptable only when the nodes to depth fall by more than that, which the time to depth ratio of E2 already states.
- E4. Hash 256: a difference near zero is the expected result and is neither a gain nor a failure. A width that is worse than `w1` at Hash 256 by more than the warn line is dropped, because it would lose strength in the conditions of the chess22k games.

Choice. Among the widths that survive D1 to D4 and meet P1 and P2, the width with a net gain under E2 and the support of E1 is selected. If both widths show a net gain, the one with the larger time to depth gain over `w1` is selected, and if the two are within the variation of `w1` between passes, the narrower width (the smaller change to the table) is selected. If no width has a net gain, or the evidence of E1 and E2 disagrees, no width is selected and the direct-mapped table is kept. A null result is recorded as the outcome of the experiment, with every run, and is not retried with other conditions. No SPRT is part of this rule: a selected width is only eligible for a strength decision by the owner.

### Acceptance criteria (frozen with the selection rule, before any measurement)

1. Every test of steps 1 to 3 passes. At width 1 every pinned value is unchanged, with no flag and with `-Dvex.tt.ways=1`, and the full regression passes without a changed expectation. At widths 2 and 4 every shifted expectation is traced to a depth probe and listed with its reason. Perft counts and the mirror symmetry test are unchanged.
2. One-way equivalence: the 31 signature rows of `w1` equal those of the reference jar in every column but `elapsed_ns`.
3. The entry count of every width equals that of the reference at every Hash value tested, and the Hash option behaves as before.
4. Scaffolding cost (P1): the gate for reference against `w1` is at or below the warn line (median time ratio of 1.03) with `same_nodes` true.
5. The gate for reference against `w2` and against `w4` does not fail (median time ratio of 1.05 or less), otherwise D2 drops the width. A warn between 1.03 and 1.05 is reported as it is and is justified only by the evidence of E1 and E2.
6. The warm runs exist for every width at Hash 16, 64 and 256, cold and warm, at depth 13 and 15, and each file carries its command line, jar sha256, host memory minimum and the sha256 of the sequence file.
7. The contamination probe shows no increase over the reference in results that differ from the cold search beyond the warm-up noise of the control columns, at every width (D3).
8. The selection rule yields at most one width, or none. Results are reported with the conditions that produced them for every build and width. A pass of these criteria means the selected width is eligible for a strength decision, and says nothing about Elo.
