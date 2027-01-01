# Flux second phase: TranspositionTable probe hotspot assessment

Date: 2026-12-20. Tracked in #545 under Flux (#400). Plan: `docs/superpowers/plans/2026-12-20-throughput-after-empyrean.md` (revision 2).

## 1. Question and scope

Is a bounded, tree-preserving optimization to `TranspositionTable.probeData` (or `store`) justified by current evidence as a shared optimization benefiting both Classical and Empyrean I?

Constraint check: this assessment must remain strictly kind-1 (identical search tree, identical moves and scores) and distinguish sampled JFR CPU attribution from measured hardware cache misses.

## 2. Measured evidence (and what is not measured)

Sampled JFR CPU attribution (native Windows Azul Zulu `21.0.10+7-LTS`, depth 16, `DebugNonSafepoints`, 1 ms period, frozen baseline `af6c507f`, Hash 16 MB):

- **Classical** (`3,638` samples): `TranspositionTable.probeData` is `6.4%` self and `6.9%` inclusive. Line 153 (`long check = table.get(idx * 2);`) holds `224` of `233` self samples (`96%`). Line 154 (`table.get(idx * 2 + 1)`) holds `0` samples. Line 148 (`helperDiagnosticsEnabled`) holds `4` samples. `TranspositionTable.store` is `0.7%` inclusive.
- **Empyrean I** (`4,817` samples): `TranspositionTable.probeData` is `7.6%` self and `8.1%` inclusive. Line 153 holds `356` of `368` self samples (`97%`). Line 154 holds `1` sample. Line 148 holds `6` samples.

Counts (depth 13, Hash 16 MB, WSL diagnostic):
- Classical: `12,812,059` probes, `2,016,218` hits (`15.74%`).
- Empyrean I: `12,923,759` probes, `1,835,111` hits (`14.20%`).

**What is not measured:** no hardware PMU counter data exists (`AMDuProfCLI=false`, `intel_pcm=false`, WSL `perf` absent). Attributing `96%` to `97%` of `probeData` samples to line 153 is **sampled CPU attribution only**. It is consistent with a memory-latency stall on the first word of a 16-byte entry, and the near-zero count on line 154 is consistent with spatial locality once the line is loaded, but L1/L2/L3 miss rates, DRAM latency, and TLB miss rates have **not** been directly measured.

## 3. Code and architecture review

In `TranspositionTable.java`:
- Backing store: `AtomicLongArray` with two consecutive longs per entry (16 bytes): `check = key ^ data` at `idx * 2`, `data` at `idx * 2 + 1`.
- Index: `(int) (key ^ (key >>> 32)) & mask` (power-of-two direct-mapped).
- `probeData` (lines 147 to 166): checks `helperDiagnosticsEnabled`, computes `idx`, performs two `table.get(...)` volatile loads, checks `statsEnabled`, compares `(check ^ data) == key`.
- `store` (lines 267 to 289): reads existing pair, checks replacement policy, then performs two `table.set(...)` volatile stores (`data`, then `check`).
- Call site (`Searcher.java:1502 to 1518`): called right after draw/ply/horizon checks and branched on immediately (`ttHit`, `ttScoreUsable`, `applyTtBound`, cutoff return). No independent work sits between computing `zobrist` and consuming `ttData`.

## 4. Candidate TT optimizations evaluated

| Idea | Tree-preserving? | Expected impact on x86-64 | Prior evidence / blocker | Verdict |
|---|---|---|---|---|
| Software prefetch / async early load (tenfold H01) | Yes | Reported 0.6% to 2.8% in C++ engines; tenfold estimate 1.05 (bound 1.09) | No supported Java prefetch API exists (`sun.misc.Unsafe` prefetch removed in JDK 9, JDK-8068977; prior-art D11.6). Moving `table.get` to the parent merely moves the same blocking load. JNI/FFM per-node downcalls cost more than the lookup. | **Deferred** (no viable Java primitive) |
| Weaker memory ordering: `getOpaque`/`setOpaque` (W2-5) | Yes (single-thread); concurrency proof required for Lazy SMP | `probeData` volatile load on x86-64 is a plain `mov` (no hardware fence). `store` volatile fences sit inside a `0.7%` inclusive method, bounding theoretical gain to a fraction of `0.7%`. | Requires written JMM publication proof across `resize()`, `clear()`, generation ticks, and Lazy SMP, plus owner escalation before retention (plan section 10). | **Deferred** (expected gain on x86-64 far below complexity and escalation cost) |
| Replace `AtomicLongArray` with plain `long[]` | Yes (single-thread); unsafe for Lazy SMP 64-bit atomicity guarantees | Minimal on x86-64: C2 intrinsifies `AtomicLongArray.get` directly onto the backing array. | Breaks documented lock-free contract (`TranspositionTable` Javadoc; JLS 17.7). | **Rejected** |
| Remove `helperDiagnosticsEnabled` / `statsEnabled` branches | Yes | ~0.1% (`4/3,638` Classical, `6/4,817` NNUE samples) | Well below measurement uncertainty (~1%). | **Dropped** |
| Bucketed / 4-way associative layout | **No** (tree change) | Previously tested: no width selected (`archive/tt-bucket-width-qualification-20261211`). | Belongs to Horizon (#401) and SPRT. | **Out of scope** |
| In-entry static eval / quiescence TT probe | **No** (tree change) | Prior research estimated 1% to 2% ("not recommended"). | Belongs to Horizon (#401) and SPRT. | **Out of scope** |
| Large pages (`-XX:+UseLargePages`) | Yes | Unmeasured; JVM launch flag, not a code change. Most relevant at Hash 64 MB or larger (gate is fixed at 16 MB). | Plan section 6 treats this as a deployment recommendation, not a code change. | **Optional future flag check** |

## 5. Decision

**No code-level, bounded, tree-preserving transposition-table optimization is implemented in this cycle.** The available evidence does not justify one: the dominant sampled line (`probeData:153`) lacks a non-blocking prefetch primitive in Java, `store` is too small (`0.7%` inclusive) to justify `setOpaque` JMM/Lazy SMP risk on x86-64, and layout changes alter the search tree.

If future hardware PMU profiling (for example AMD uProf on native Windows) becomes available, measuring L3/DRAM miss rates and dTLB miss rates at both Hash 16 MB and Hash 64 MB would clarify whether a JVM large-pages flag (`-XX:+UseLargePages`) is worth recommending for real play.
