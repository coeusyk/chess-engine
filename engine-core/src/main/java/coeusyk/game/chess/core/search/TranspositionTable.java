package coeusyk.game.chess.core.search;

import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicLongArray;
import java.util.function.BooleanSupplier;

import coeusyk.game.chess.core.models.Move;

/**
 * Transposition table backed by an {@link AtomicLongArray} for lock-free
 * concurrent access.  Each logical entry occupies two consecutive longs:
 * index {@code i*2} holds a check word and index {@code i*2+1} holds all
 * other fields packed into a single data word.
 *
 * <p>Bit layout of the data word:
 * <pre>
 *   bits 63-34: score      (30-bit signed, range ±536M — covers all engine scores)
 *   bits 33-18: bestMove   (16-bit; 0xFFFF = Move.NONE sentinel)
 *   bits 17-10: depth      (8-bit unsigned)
 *   bits  9- 8: bound      (2-bit ordinal: EXACT=0, LOWER_BOUND=1, UPPER_BOUND=2)
 *   bits  7- 0: generation (8-bit byte)
 * </pre>
 *
 * <p><b>Lock-free key/data association.</b> The check word and data word are
 * two independent {@link AtomicLongArray} slots. There is no JMM guarantee
 * tying a read of one to a read of the other: a probe that reads the check
 * word before a concurrent store's write, and then reads the data word after
 * that same store's write, can pair an old check word with a new data word.
 * (An earlier version of this class stored the raw key in the check word and
 * relied on "data is written before key" plus "reader reads key before data"
 * to rule this out — that reasoning only orders each store's own two writes
 * against each other, not against a concurrent reader's two independent
 * reads, so the mixed pairing was still observable.)
 *
 * <p>The check word therefore stores {@code key ^ data} rather than the raw
 * key. A probe recomputes {@code candidateKey = check ^ data} from whatever
 * pair of words it read and compares that to the requested key. Any read
 * that mixes a check word from one store with a data word from a different
 * store almost certainly fails this comparison (only a coincidental 64-bit
 * XOR collision would slip through), so a torn read is treated as a miss
 * instead of returning a corrupted hit. This also defeats the ABA case where
 * a slot is stored to for key A, then key B, then key A again with a
 * different depth/score: re-reading the raw key alone would not detect that,
 * since the raw key word is identical across both writes for A, but the
 * data-dependent check word differs between the two.
 *
 * <p>Write-write races on the same slot are accepted: two threads may
 * independently write check and data, potentially mixing them. Whatever the
 * pairing, either it fails the check and is treated as a miss, or the
 * derived key happens to match and the data returned is exactly the data
 * from the write that produced that check word — no incorrect search
 * behaviour follows.
 *
 * <p><b>Buckets.</b> The entries are grouped into buckets of {@link #ways()}
 * consecutive slots (a check word then a data word per slot, so {@code 2 * ways()}
 * consecutive longs). A key maps to one bucket and may live in any of its slots.
 * The total number of entries, the entry format and the rounding and cap of the
 * table size are those of the direct-mapped table this replaces: only the number
 * of buckets, {@code entryCount / ways()}, differs from the number of slots of the
 * old layout. Each slot is validated on its own by the XOR check above, so a torn
 * or mixed read of one slot is a miss for that slot and does not affect the others.
 *
 * <p><b>Experimental width.</b> The width is one of 1, 2 or 4 and is a property of
 * the JVM, {@link #WAYS}, read once from {@code -Dvex.tt.ways} (default 1). It is
 * not a UCI option and not a field of the table. With a width of 1 the table is the
 * direct-mapped table: the same slot index, the same replacement rule and the same
 * words in the array (the only difference is that a key of zero is not stored). One
 * implementation serves every width. The loops are bounded by {@link #ways()},
 * which returns the constant {@code WAYS}; the method is overridden only by test
 * subclasses, so in production the JIT sees a class with no overrides loaded,
 * inlines the call and folds the constant, and the loops are those of a fixed
 * width. This scaffolding exists so that two layouts can be compared at equal
 * memory with one jar; it is removed, with the property, when a layout is chosen.
 *
 * <p><b>Duplicates.</b> Publication is two independent atomic writes into one slot,
 * with no atomic 128-bit store and no lock, and the XOR check does not make two
 * concurrent writers exclusive. Two threads storing the same key can each find no
 * matching slot, pick different victims, and leave the key in two slots of the same
 * bucket. This is accepted. Every duplicate is a complete, valid entry for the key
 * (each is validated by its own check word), so any of them is a correct answer.
 * {@link #probeData(long)} reads every slot of the bucket and returns the matching entry with
 * the greatest depth, the lowest slot on a tie, so the result does not depend on
 * which writer placed which copy. {@link #store} refreshes the deepest matching
 * slot only and never writes a third copy: duplicates cannot multiply, and the
 * shallower copy is replaced as an ordinary victim once it is the weakest slot.
 * A single thread never creates a duplicate.
 *
 * <p>The replacement policy keeps the depth-preferred rule of the direct-mapped
 * table for a key that is already present, and chooses a victim for a new key:
 * <ol>
 *   <li>The key is present: the deepest matching slot is replaced only when the
 *       new depth &ge; its depth or it is stale ({@link #AGE_THRESHOLD}
 *       generations old). Otherwise the store is refused and nothing else in the
 *       bucket changes.</li>
 *   <li>The key is absent: an empty slot (lowest index), else a stale slot (oldest
 *       first, then shallowest, then lowest index), else the fresh slot with the
 *       smallest depth (oldest first on a tie, then lowest index). The new entry is
 *       always written, as in the direct-mapped table.</li>
 * </ol>
 *
 * <p><b>The zero key.</b> A Zobrist key of zero is improbable (about 2^-64 per position)
 * but not impossible, and nothing here relies on it being impossible. The rule is
 * fixed and the same at every width: a position whose key is zero is never cached.
 * {@link #store} returns without writing, without touching a counter and without
 * evicting anything, and {@link #probeData(long)} and {@link #probe(long)} return a
 * miss (a probe is still counted as a probe when statistics are enabled). The reason
 * is the layout. A slot is valid when its check word XOR its data word equals the
 * key, and an unwritten slot reads as a derived key of zero, so a stored zero key
 * would be indistinguishable from an empty slot, could never be found again, and
 * would evict a live entry for nothing. The search is unaffected apart from that one
 * position getting no table service: a miss is always a legal answer. An all-zero
 * data word is different and is an ordinary entry (depth 0, score 0, no move, an
 * exact bound, generation 0); only the derived key decides whether a slot is empty.
 * This is the one place where a width of 1 differs from the previous direct-mapped
 * table, which wrote such a key into its slot, where it could not be found.
 *
 * <p>The replacement decision's own reads of the bucket are subject to the same
 * write-write races noted above; that can only affect which entry loses a
 * collision, never what a probe returns for a mismatched pairing.
 */
public class TranspositionTable {
    private static final int DEFAULT_SIZE_MB = 64;
    private static final int APPROX_ENTRY_BYTES = 16;
    private static final int MAX_ENTRY_COUNT = 1 << 24;

    /**
     * Slots per bucket of this JVM: 1, 2 or 4, from {@code -Dvex.tt.ways}, default 1 (the direct-mapped table, so a
     * build with no flag behaves as the previous table). Experiment only, see the class comment. A static final, so that
     * the JIT treats it as a constant. The value must be exactly {@code 1}, {@code 2} or {@code 4}: anything else,
     * including an unparseable or empty string, fails at class initialization, so a mistyped flag cannot silently run a
     * different layout.
     */
    static final int WAYS = configuredWays();

    static final String WAYS_PROPERTY = "vex.tt.ways";

    private static int configuredWays() {
        String value = System.getProperty(WAYS_PROPERTY);
        if (value == null) {
            return 1;
        }
        switch (value) {
            case "1": return 1;
            case "2": return 2;
            case "4": return 4;
            default:
                throw new IllegalStateException(WAYS_PROPERTY + " must be 1, 2 or 4, was '" + value + "'");
        }
    }

    /**
     * Slots per bucket of this table. Called by the constructor through {@link #resize}, so an override must return a
     * constant. Only test subclasses override it, to run every width in one JVM.
     */
    int ways() {
        return WAYS;
    }

    private AtomicLongArray table;
    private int entryCount;
    private int bucketMask;

    // AtomicLong counters for optional probe/hit statistics.
    private final AtomicLong probes = new AtomicLong(0);
    private final AtomicLong hits   = new AtomicLong(0);

    // Replacement counters, gated by the same statsEnabled flag as the probe counters. They classify the
    // outcome of every store that reached the replacement decision (a key of zero is not counted).
    private final AtomicLong storeCalls            = new AtomicLong(0);
    private final AtomicLong emptyFills            = new AtomicLong(0);
    private final AtomicLong sameKeyUpdates        = new AtomicLong(0);
    private final AtomicLong sameKeyRefusals       = new AtomicLong(0);
    private final AtomicLong staleEvictions        = new AtomicLong(0);
    private final AtomicLong freshEvictions        = new AtomicLong(0);
    private final AtomicLong freshDeeperEvictions  = new AtomicLong(0);

    // Stats are off by default — AtomicLong CAS on every probe measurably impacts NPS.
    // Call enableStats() before a dedicated stats pass; never during search.
    private volatile boolean statsEnabled = false;

    // Threshold (in generation ticks) beyond which a stored entry is considered
    // stale and always evicted on the next store() collision, regardless of depth.
    // Age is the unsigned distance (currentGeneration - e.generation()) & 0xFF, in [0, 255]
    // (see ageOf). A signed byte comparison would read every entry 128..255 generations old
    // as brand new (issue #266). The generation is 8 bits, so a distance of 256 aliases to 0.
    // Default 4 means entries from the last 3 moves are preserved by depth-preference;
    // entries 4 or more moves old are freely replaced by any new entry.
    static final byte AGE_THRESHOLD = 4;

    // Per-search generation counter.  Incremented once at the start of each
    // new move's search.
    private volatile byte currentGeneration = 0;
    private final boolean helperDiagnosticsEnabled;
    private final ThreadLocal<HelperTrace> helperTrace;
    private volatile long generationEpoch;
    private volatile long clearEpoch;
    private volatile long resizeEpoch;

    public TranspositionTable() {
        this(DEFAULT_SIZE_MB);
    }

    public TranspositionTable(int sizeMb) {
        this(sizeMb, false);
    }

    public TranspositionTable(int sizeMb, boolean helperDiagnosticsEnabled) {
        this.helperDiagnosticsEnabled = helperDiagnosticsEnabled;
        this.helperTrace = helperDiagnosticsEnabled ? new ThreadLocal<>() : null;
        resize(sizeMb);
    }

    public void resize(int sizeMb) {
        // Caller must ensure no search thread or helper can access this table.
        if (sizeMb <= 0) {
            throw new IllegalArgumentException("table size must be > 0 MB");
        }
        if (helperDiagnosticsEnabled) {
            resizeEpoch++;
        }

        long bytes = (long) sizeMb * 1024L * 1024L;
        long desiredEntries = Math.max(1L, bytes / APPROX_ENTRY_BYTES);
        long cappedDesiredEntries = Math.min(desiredEntries, (long) MAX_ENTRY_COUNT);

        int ec = 1;
        while (ec < cappedDesiredEntries) {
            ec <<= 1;
        }

        entryCount = ec;
        table = new AtomicLongArray(ec * 2);
        bucketMask = (ec / ways()) - 1;
        resetStatsInternal();
    }

    /**
     * Returned by {@link #probeData(long)} when no slot of the bucket holds {@code key}. A stored data word never has
     * all of its bits set: the 2-bit bound field is 0, 1 or 2 ({@link #pack} writes the ordinal of a
     * {@link TTBound}), never 3, so this value cannot be a real entry.
     */
    public static final long MISS = -1L;

    /**
     * Looks up {@code key} and returns the packed data word, or {@link #MISS}. Read the fields with
     * {@link #scoreOf}, {@link #bestMoveOf}, {@link #depthOf} and {@link #boundOf}. This is the search's probe: it
     * allocates nothing, where {@link #probe(long)} builds an {@link Entry} per hit.
     */
    public long probeData(long key) {
        if (helperDiagnosticsEnabled) {
            recordHelperActivity(false);
        }
        final int longs = ways() << 1;
        int base = bucketBase(key, longs);
        long found = MISS;
        int foundDepth = -1;
        // Every slot is validated on its own. All of them are read, so that duplicates left by concurrent writers
        // resolve to the deepest copy (lowest slot on a tie) whatever order they were written in.
        for (int s = 0; s < longs; s += 2) {
            long data = table.get(base + s + 1);
            long derivedKey = table.get(base + s) ^ data;
            if (derivedKey != 0L && derivedKey == key) {
                int depth = depthOf(data);
                if (depth > foundDepth) {
                    found = data;
                    foundDepth = depth;
                }
            }
        }
        if (statsEnabled) {
            probes.incrementAndGet();
            if (foundDepth >= 0) {
                hits.incrementAndGet();
            }
        }
        return found;
    }

    /**
     * Decoded view of {@link #probeData(long)}, or {@code null} on a miss. It allocates one {@link Entry} per hit, so
     * the search does not use it; it is for tests and tools that want the fields by name.
     */
    public Entry probe(long key) {
        long data = probeData(key);
        return data == MISS ? null : unpack(key, data);
    }

    /** Score field of a data word, sign-extended from 30 bits. */
    public static int scoreOf(long data) {
        return ((int) ((data >>> 34) & 0x3FFF_FFFFL) << 2) >> 2;
    }

    /** Best move field of a data word, {@link Move#NONE} if none was stored. */
    public static int bestMoveOf(long data) {
        int rawMove = (int) ((data >>> 18) & 0xFFFF);
        return (rawMove == 0xFFFF) ? Move.NONE : rawMove;
    }

    /** Depth field of a data word. */
    public static int depthOf(long data) {
        return (int) ((data >>> 10) & 0xFF);
    }

    /** Bound field of a data word. */
    public static TTBound boundOf(long data) {
        return decodeBound((int) ((data >>> 8) & 0x3));
    }

    /** Unpacks the data word into an {@link Entry}. */
    private static Entry unpack(long key, long data) {
        return new Entry(key, bestMoveOf(data), depthOf(data), scoreOf(data), boundOf(data), (byte) (data & 0xFF));
    }

    private static TTBound decodeBound(int boundOrdinal) {
        return switch (boundOrdinal) {
            case 0 -> TTBound.EXACT;
            case 1 -> TTBound.LOWER_BOUND;
            case 2 -> TTBound.UPPER_BOUND;
            default -> TTBound.EXACT;
        };
    }

    /** Packs entry fields into the 64-bit data word. */
    static long pack(int score, int bestMove, int depth, TTBound bound, byte generation) {
        long packedMove = (bestMove == Move.NONE) ? 0xFFFFL : (bestMove & 0xFFFFL);
        return ((long) (score & 0x3FFF_FFFF) << 34)
             | (packedMove                   << 18)
             | ((long) (depth & 0xFF)        << 10)
             | ((long) (bound.ordinal() & 0x3) << 8)
             | (generation & 0xFFL);
    }

    /**
     * Enables probe/hit statistics tracking. Off by default to avoid
     * AtomicLong CAS overhead on the hot search path. Call before a
     * dedicated stats pass; never during normal search.
     */
    public void enableStats() {
        statsEnabled = true;
        resetStats();
    }

    /**
     * Increments the generation counter.  Call once at the start of each new
     * move's search so that entries written in previous searches are treated as
     * old-generation and can be freely evicted by shallower entries in the
     * current search.
     */
    public void incrementGeneration() {
        if (helperDiagnosticsEnabled) {
            generationEpoch++;
        }
        currentGeneration = (byte) (currentGeneration + 1);
    }

    /** Unsigned generation distance in [0, 255]; a signed byte compare would misread 128..255 as negative. */
    static int ageOf(byte currentGeneration, byte entryGeneration) {
        return (currentGeneration - entryGeneration) & 0xFF;
    }

    /**
     * Stores an entry into the key's bucket using a generation-age-aware,
     * depth-preferred replacement scheme. Every slot of the bucket is read once. Then:
     * <ol>
     *   <li>Key present (deepest matching slot, lowest index on a tie): replace that
     *       slot when its age is ≥ {@link #AGE_THRESHOLD} or the new depth ≥ its
     *       depth; otherwise refuse the store and leave the bucket unchanged.
     *       Age is the unsigned distance computed by {@link #ageOf}.</li>
     *   <li>Key absent, an empty slot exists: fill the lowest-index empty slot.</li>
     *   <li>Key absent, no empty slot, some slots are stale (age ≥ threshold): replace
     *       the oldest stale slot, the shallowest on a tie, the lowest index after that.</li>
     *   <li>Key absent, every slot fresh: replace the slot with the smallest depth,
     *       the oldest on a tie, the lowest index after that. The new entry is
     *       always written, so a new position is never turned away.</li>
     * </ol>
     * The choice is a pure function of the slots read, the generation and the
     * new depth, so a single thread always gets the same victim. A key of zero is
     * ignored (see the class comment).
     *
     * <p>Entries from the most recent {@code AGE_THRESHOLD - 1} searches are
     * preserved by the depth-preference rule, avoiding premature eviction of
     * deep results from adjacent positions in the game tree.
     */
    public void store(long key, int bestMove, int depth, int score, TTBound bound) {
        if (key == 0L) {
            return;
        }
        if (helperDiagnosticsEnabled) {
            recordHelperActivity(true);
        }
        final int longs = ways() << 1;
        final int base = bucketBase(key, longs);
        final byte generation = currentGeneration;

        int matchSlot = -1;
        int matchDepth = -1;
        long matchData = 0L;
        int victimSlot = -1;
        long victimRank = Long.MAX_VALUE;
        int victimDepth = 0;
        int victimTier = 0;
        for (int s = 0; s < longs; s += 2) {
            long data = table.get(base + s + 1);
            long derivedKey = table.get(base + s) ^ data;
            if (derivedKey == key) {
                int slotDepth = depthOf(data);
                if (slotDepth > matchDepth) {
                    matchSlot = s;
                    matchDepth = slotDepth;
                    matchData = data;
                }
                continue;
            }
            // Lower rank is evicted first: tier 0 empty, tier 1 stale, tier 2 fresh.
            int slotDepth = depthOf(data);
            long rank;
            int tier;
            if (derivedKey == 0L) {
                tier = 0;
                rank = 0L;
            } else {
                int age = ageOf(generation, (byte) data);
                if (age >= AGE_THRESHOLD) {
                    tier = 1;
                    rank = (1L << 20) | ((long) (255 - age) << 8) | slotDepth;
                } else {
                    tier = 2;
                    rank = (2L << 20) | ((long) slotDepth << 8) | (255 - age);
                }
            }
            if (rank < victimRank) {
                victimRank = rank;
                victimSlot = s;
                victimDepth = slotDepth;
                victimTier = tier;
            }
        }

        int target;
        if (matchSlot >= 0) {
            boolean replace = ageOf(generation, (byte) matchData) >= AGE_THRESHOLD || depth >= matchDepth;
            if (statsEnabled) {
                storeCalls.incrementAndGet();
                (replace ? sameKeyUpdates : sameKeyRefusals).incrementAndGet();
            }
            if (!replace) {
                return;
            }
            target = matchSlot;
        } else {
            target = victimSlot;
            if (statsEnabled) {
                storeCalls.incrementAndGet();
                if (victimTier == 0) {
                    emptyFills.incrementAndGet();
                } else if (victimTier == 1) {
                    staleEvictions.incrementAndGet();
                } else {
                    freshEvictions.incrementAndGet();
                    if (victimDepth > depth) {
                        freshDeeperEvictions.incrementAndGet();
                    }
                }
            }
        }
        long data = pack(score, bestMove, depth, bound, generation);
        table.set(base + target + 1, data);        // data before check word
        table.set(base + target, key ^ data);      // (order no longer load-bearing; see class doc)
    }

    /**
     * Returns occupied-entries-per-mille (0–1000) based on a 1000-slot sample,
     * counting only slots that hold a current-or-recent-generation entry
     * (age &lt; {@link #AGE_THRESHOLD}).  This gives a meaningful "live occupancy"
     * reading that falls back toward 0 between searches rather than staying
     * permanently at 1000 once the table has been fully populated.
     *
     * <p>Sampling avoids a full O(N) scan on the hot reporting path.  Sample
     * {@code i} reads slot {@code i % ways()} of bucket {@code i * stride}, with
     * {@code stride = bucketCount / sampleSize}: the buckets are evenly spread and
     * every slot position is sampled equally often. Stepping through the entries
     * with a fixed stride would read only slot 0 (or slots 0 and 2) of each bucket
     * at most table sizes, and since a bucket fills from its lowest empty slot,
     * that would overstate the occupancy of a table that is not yet full. With a
     * width of 1 the samples are those of the direct-mapped table.
     */
    public int hashfull() {
        if (helperDiagnosticsEnabled) {
            recordHelperActivity(false);
        }
        final int ways = ways();
        final int buckets = entryCount / ways;
        if (buckets == 0) {
            return 0;
        }
        final int sampleSize = Math.min(1000, buckets);
        final int stride = Math.max(1, buckets / sampleSize);
        int recent = 0;
        byte gen = currentGeneration;
        for (int i = 0; i < sampleSize; i++) {
            int slotBase = (i * stride * ways + (i % ways)) * 2;
            long check = table.get(slotBase);
            if (check != 0L) {
                long data = table.get(slotBase + 1);
                byte entryGen = (byte) (data & 0xFF);
                if (ageOf(gen, entryGen) < AGE_THRESHOLD) {
                    recent++;
                }
            }
        }
        return recent * 1000 / sampleSize;
    }

    public int getEntryCount() {
        return entryCount;
    }

    public double getHitRate() {
        if (helperDiagnosticsEnabled) {
            recordOtherHelperActivity();
        }
        long p = probes.get();
        return p == 0 ? 0.0 : (double) hits.get() / p;
    }

    public long getProbes() {
        if (helperDiagnosticsEnabled) {
            recordOtherHelperActivity();
        }
        return probes.get();
    }

    public long getHits() {
        if (helperDiagnosticsEnabled) {
            recordOtherHelperActivity();
        }
        return hits.get();
    }

    /**
     * Clears all entries.  Iterates every slot; O(N) but only called on
     * {@code ucinewgame} or explicit resize.
     */
    public void clear() {
        if (helperDiagnosticsEnabled) {
            clearEpoch++;
        }
        int len = table.length();
        for (int i = 0; i < len; i++) {
            table.set(i, 0L);
        }
        resetStatsInternal();
    }

    public void resetStats() {
        if (helperDiagnosticsEnabled) {
            recordOtherHelperActivity();
        }
        resetStatsInternal();
    }

    private void resetStatsInternal() {
        probes.set(0);
        hits.set(0);
        storeCalls.set(0);
        emptyFills.set(0);
        sameKeyUpdates.set(0);
        sameKeyRefusals.set(0);
        staleEvictions.set(0);
        freshEvictions.set(0);
        freshDeeperEvictions.set(0);
    }

    public DiagnosticSnapshot diagnosticSnapshot() {
        return helperDiagnosticsEnabled
                ? new DiagnosticSnapshot(generationEpoch, clearEpoch, resizeEpoch)
                : null;
    }

    public void beginHelperDiagnostics(
            long searchId,
            int helperId,
            DiagnosticSnapshot searchStart,
            BooleanSupplier aborted
    ) {
        if (helperDiagnosticsEnabled && searchStart != null) {
            helperTrace.set(new HelperTrace(searchId, helperId, searchStart, aborted));
        }
    }

    public HelperActivity endHelperDiagnostics() {
        if (!helperDiagnosticsEnabled) {
            return null;
        }
        HelperTrace trace = helperTrace.get();
        helperTrace.remove();
        return trace == null ? null : trace.snapshot();
    }

    private void recordHelperActivity(boolean write) {
        HelperTrace trace = helperTrace.get();
        if (trace != null) {
            trace.record(write, generationEpoch, clearEpoch, resizeEpoch);
        }
    }

    private void recordOtherHelperActivity() {
        HelperTrace trace = helperTrace.get();
        if (trace != null) {
            trace.recordOther(generationEpoch, clearEpoch, resizeEpoch);
        }
    }

    public record DiagnosticSnapshot(long generation, long clear, long resize) {
    }

    public record HelperActivity(
            long searchId,
            int helperId,
            long reads,
            long writes,
            long other,
            long readsAfterAbort,
            long writesAfterAbort,
            long otherAfterAbort,
            long readsAfterGeneration,
            long writesAfterGeneration,
            long otherAfterGeneration,
            long readsAfterClear,
            long writesAfterClear,
            long otherAfterClear,
            long readsAfterResize,
            long writesAfterResize,
            long otherAfterResize
    ) {
        public long afterAbort() { return readsAfterAbort + writesAfterAbort + otherAfterAbort; }
        public long afterGeneration() { return readsAfterGeneration + writesAfterGeneration + otherAfterGeneration; }
        public long afterClear() { return readsAfterClear + writesAfterClear + otherAfterClear; }
        public long afterResize() { return readsAfterResize + writesAfterResize + otherAfterResize; }
    }

    private static final class HelperTrace {
        private final long searchId;
        private final int helperId;
        private final DiagnosticSnapshot searchStart;
        private final BooleanSupplier aborted;
        private long reads, writes, other;
        private long readsAfterAbort, writesAfterAbort, otherAfterAbort;
        private long readsAfterGeneration, writesAfterGeneration, otherAfterGeneration;
        private long readsAfterClear, writesAfterClear, otherAfterClear;
        private long readsAfterResize, writesAfterResize, otherAfterResize;

        private HelperTrace(long searchId, int helperId, DiagnosticSnapshot searchStart, BooleanSupplier aborted) {
            this.searchId = searchId;
            this.helperId = helperId;
            this.searchStart = searchStart;
            this.aborted = aborted;
        }

        private void record(boolean write, long generation, long clear, long resize) {
            boolean wasAborted = aborted.getAsBoolean();
            if (write) writes++; else reads++;
            if (wasAborted) {
                if (write) writesAfterAbort++; else readsAfterAbort++;
            }
            if (generation != searchStart.generation()) {
                if (write) writesAfterGeneration++; else readsAfterGeneration++;
            }
            if (clear != searchStart.clear()) {
                if (write) writesAfterClear++; else readsAfterClear++;
            }
            if (resize != searchStart.resize()) {
                if (write) writesAfterResize++; else readsAfterResize++;
            }
        }

        private void recordOther(long generation, long clear, long resize) {
            boolean wasAborted = aborted.getAsBoolean();
            other++;
            if (wasAborted) otherAfterAbort++;
            if (generation != searchStart.generation()) otherAfterGeneration++;
            if (clear != searchStart.clear()) otherAfterClear++;
            if (resize != searchStart.resize()) otherAfterResize++;
        }

        private HelperActivity snapshot() {
            return new HelperActivity(searchId, helperId, reads, writes, other,
                    readsAfterAbort, writesAfterAbort, otherAfterAbort,
                    readsAfterGeneration, writesAfterGeneration, otherAfterGeneration,
                    readsAfterClear, writesAfterClear, otherAfterClear,
                    readsAfterResize, writesAfterResize, otherAfterResize);
        }
    }

    /** Index into the long array of the first long of the key's bucket. The fold is that of the old slot index. */
    private int bucketBase(long key, int longsPerBucket) {
        return ((int) (key ^ (key >>> 32)) & bucketMask) * longsPerBucket;
    }

    /**
     * Immutable snapshot of a TT entry.  Constructed on-the-fly by
     * {@link #probe(long)} from the packed data long; the search reads the packed word directly instead.
     * <p>bestMove is either a 16-bit packed move (bits 0-5 from, 6-11 to, 12-15 flag)
     * or {@link coeusyk.game.chess.core.models.Move#NONE} (-1) if no move was stored.
     */
    public record Entry(long key, int bestMove, int depth, int score, TTBound bound, byte generation) {
    }

    /**
     * Snapshot of transposition-table statistics at a point in time.
     *
     * @param probes   total probe calls since last {@link #resetStats()} / {@link #clear()}
     * @param hits     successful probes (key matched) in the same window
     * @param hashfull occupied entries per mille (0–1000), matching the UCI {@code hashfull} convention
     */
    public record TTStats(long probes, long hits, int hashfull) {
        /** Hit rate in [0.0, 1.0]; returns 0.0 when no probes have been made. */
        public double hitRate() {
            return probes == 0 ? 0.0 : (double) hits / probes;
        }
    }

    /** Returns a point-in-time snapshot of TT statistics. */
    public TTStats getStats() {
        return new TTStats(probes.get(), hits.get(), hashfull());
    }

    /**
     * Outcome counts of the stores made while {@link #enableStats()} was in effect. Every store that reached the
     * replacement decision falls in exactly one of the last six classes (a key of zero is not counted):
     * {@code storeCalls == emptyFills + sameKeyUpdates + sameKeyRefusals + staleEvictions + freshEvictions}.
     *
     * @param storeCalls           stores counted
     * @param emptyFills           written into an empty slot
     * @param sameKeyUpdates       the key was present and the new entry replaced it
     * @param sameKeyRefusals      the key was present, fresh and deeper, and the new entry was dropped
     * @param staleEvictions       a different key's stale entry was overwritten
     * @param freshEvictions       a different key's fresh entry (age below {@link #AGE_THRESHOLD}) was overwritten
     * @param freshDeeperEvictions the subset of {@code freshEvictions} whose evicted depth exceeded the new depth
     */
    public record ReplacementStats(long storeCalls, long emptyFills, long sameKeyUpdates, long sameKeyRefusals,
                                   long staleEvictions, long freshEvictions, long freshDeeperEvictions) {
    }

    /** Point-in-time replacement counters; all zero unless {@link #enableStats()} was called. */
    public ReplacementStats getReplacementStats() {
        return new ReplacementStats(storeCalls.get(), emptyFills.get(), sameKeyUpdates.get(), sameKeyRefusals.get(),
                staleEvictions.get(), freshEvictions.get(), freshDeeperEvictions.get());
    }
}
