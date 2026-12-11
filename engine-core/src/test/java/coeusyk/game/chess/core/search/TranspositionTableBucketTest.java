package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLongArray;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The buckets of {@link TranspositionTable} at widths 1, 2 and 4: capacity, collision survival, the deterministic
 * choice of a victim, same-key depth preference, generation handling, the zero key, duplicates left by concurrent
 * writers, the replacement counters, the {@code hashfull} sample, a model-based comparison against an independent
 * statement of the policy, a transcription of the direct-mapped table that the one-way table must equal word for
 * word, and a concurrent stress test. Keys of one bucket are built with {@link TtBuckets#keyInBucket}, so no test
 * depends on how the table mixes a key into an index beyond "equal folds share a bucket".
 *
 * <p>Tables are made with {@link TtWays}, so every width is tested in one JVM whatever {@code vex.tt.ways} is. The
 * hand-written scenarios of the middle part are written for four slots; the parameterized tests cover all three
 * widths with the same policy.
 */
class TranspositionTableBucketTest {

    private static final int FOLD = 7;
    private static final int W4 = 4;
    private static final byte STALE = TranspositionTable.AGE_THRESHOLD;

    private static long key(long hi) {
        return TtBuckets.keyInBucket(FOLD, hi);
    }

    private static TranspositionTable four() {
        return TtWays.table(W4, 1);
    }

    private static void put(TranspositionTable table, long key, int depth) {
        table.store(key, Move.NONE, depth, 0, TTBound.EXACT);
    }

    /** Depth of the entry the probe returns for the key, or -1 on a miss. */
    private static int depthOf(TranspositionTable table, long key) {
        TranspositionTable.Entry entry = table.probe(key);
        return entry == null ? -1 : entry.depth();
    }

    private static void advance(TranspositionTable table, int generations) {
        for (int i = 0; i < generations; i++) {
            table.incrementGeneration();
        }
    }

    private static long data(int depth, int score, byte generation) {
        return TranspositionTable.pack(score, Move.NONE, depth, TTBound.EXACT, generation);
    }

    // ---- width and capacity --------------------------------------------------------------------------------

    @Test
    void aTableOfTheJvmWidthUsesTheConfiguredConstant() {
        assertTrue(TranspositionTable.WAYS == 1 || TranspositionTable.WAYS == 2 || TranspositionTable.WAYS == 4);
        assertEquals(TranspositionTable.WAYS, new TranspositionTable(1).ways());
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 4})
    void totalCapacityIsTheDirectMappedEntryCountAtEveryWidth(int ways) throws Exception {
        // sizeMb / 16 bytes, rounded up to a power of two: the rule of the direct-mapped table, unchanged.
        int[][] expected = {{1, 65_536}, {2, 131_072}, {3, 262_144}};
        for (int[] row : expected) {
            TranspositionTable table = TtWays.table(ways, row[0]);
            assertEquals(row[1], table.getEntryCount(), "entries for " + row[0] + " MB at width " + ways);
            assertEquals(2 * row[1], TtBuckets.raw(table).length(), "two longs per entry");
            int buckets = table.getEntryCount() / ways;
            assertEquals(0, buckets & (buckets - 1), "the bucket count is a power of two");
        }
    }

    // ---- collisions and replacement order ------------------------------------------------------------------

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 4})
    void aBucketKeepsAsManyKeysAsItHasSlotsAndOneMoreEvictsTheShallowest(int ways) {
        TranspositionTable table = TtWays.table(ways, 1);
        for (int i = 1; i <= ways; i++) {
            put(table, key(i), 2 + i); // key(1) is the shallowest
        }
        for (int i = 1; i <= ways; i++) {
            assertEquals(2 + i, depthOf(table, key(i)), "key " + i);
        }

        put(table, key(ways + 1), 1);

        assertEquals(-1, depthOf(table, key(1)), "the shallowest resident goes");
        for (int i = 2; i <= ways; i++) {
            assertEquals(2 + i, depthOf(table, key(i)), "key " + i);
        }
        assertEquals(1, depthOf(table, key(ways + 1)));
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 4})
    void hashfullSamplesEverySlotPositionOfABucket(int ways) {
        TranspositionTable table = TtWays.table(ways, 1);
        int buckets = table.getEntryCount() / ways;
        // One key in every bucket, which a bucket places in its first slot: a table filled to 1/ways.
        for (int b = 0; b < buckets; b++) {
            put(table, TtBuckets.keyInBucket(b, 1), 5);
        }
        assertEquals(1000 / ways, table.hashfull(),
                "a sample that visits only the first slots of the buckets would read a full table");
    }

    @Test
    void emptySlotsFillBeforeAnythingIsEvicted() throws Exception {
        TranspositionTable table = four();
        put(table, key(1), 30);
        put(table, key(2), 30);
        put(table, key(3), 30);
        put(table, key(4), 0); // depth 0 beside three deep entries: still a free slot, so nothing is evicted

        for (long hi = 1; hi <= 3; hi++) {
            assertEquals(30, depthOf(table, key(hi)));
        }
        assertEquals(0, depthOf(table, key(4)));
        assertEquals(4, TtBuckets.occupied(TtBuckets.raw(table), TtBuckets.bucketBase(table, key(1)), W4));
    }

    @Test
    void aNewKeyIsAlwaysWrittenEvenWhenEveryResidentIsDeeper() {
        TranspositionTable table = four();
        for (long hi = 1; hi <= 4; hi++) {
            put(table, key(hi), 20);
        }
        put(table, key(5), 0);

        assertEquals(0, depthOf(table, key(5)), "a new position is never turned away");
        int survivors = 0;
        for (long hi = 1; hi <= 4; hi++) {
            if (depthOf(table, key(hi)) == 20) {
                survivors++;
            }
        }
        assertEquals(3, survivors);
    }

    @Test
    void aStaleSlotIsEvictedBeforeAFreshShallowerOne() {
        TranspositionTable table = four();
        put(table, key(1), 40);
        advance(table, STALE);
        put(table, key(2), 1);
        put(table, key(3), 2);
        put(table, key(4), 3);

        put(table, key(5), 1);

        assertEquals(-1, depthOf(table, key(1)), "a stale deep entry goes before any fresh shallow one");
        assertEquals(1, depthOf(table, key(2)));
        assertEquals(2, depthOf(table, key(3)));
        assertEquals(3, depthOf(table, key(4)));
        assertEquals(1, depthOf(table, key(5)));
    }

    @Test
    void staleVictimsGoOldestFirst() {
        TranspositionTable table = four();
        put(table, key(1), 10); // age 7 when the evictions start
        advance(table, 1);
        put(table, key(2), 2); // age 6
        advance(table, 1);
        put(table, key(3), 9); // age 5
        advance(table, 1);
        put(table, key(4), 1); // age 4
        advance(table, STALE);

        put(table, key(5), 1);
        assertEquals(-1, depthOf(table, key(1)), "the oldest stale entry first, whatever its depth");
        put(table, key(6), 1);
        assertEquals(-1, depthOf(table, key(2)));
        put(table, key(7), 1);
        assertEquals(-1, depthOf(table, key(3)));
        put(table, key(8), 1);
        assertEquals(-1, depthOf(table, key(4)));
        for (long hi = 5; hi <= 8; hi++) {
            assertEquals(1, depthOf(table, key(hi)));
        }
    }

    @Test
    void staleVictimsOfEqualAgeGoShallowestFirst() {
        TranspositionTable table = four();
        put(table, key(1), 10);
        put(table, key(2), 3);
        put(table, key(3), 7);
        put(table, key(4), 5);
        advance(table, STALE);

        put(table, key(5), 1);
        assertEquals(-1, depthOf(table, key(2)));
        put(table, key(6), 1);
        assertEquals(-1, depthOf(table, key(4)), "the next shallowest stale entry; the fresh newcomer is not a victim");
        assertEquals(10, depthOf(table, key(1)));
        assertEquals(7, depthOf(table, key(3)));
    }

    @Test
    void freshVictimsGoShallowestThenOldestThenLowestSlot() throws Exception {
        // Shallowest.
        TranspositionTable shallowest = four();
        put(shallowest, key(1), 6);
        put(shallowest, key(2), 3);
        put(shallowest, key(3), 9);
        put(shallowest, key(4), 4);
        put(shallowest, key(5), 8);
        assertEquals(-1, depthOf(shallowest, key(2)));
        assertEquals(6, depthOf(shallowest, key(1)));
        assertEquals(9, depthOf(shallowest, key(3)));
        assertEquals(4, depthOf(shallowest, key(4)));

        // Equal depth: the oldest.
        TranspositionTable oldest = four();
        put(oldest, key(1), 5); // age 2
        advance(oldest, 1);
        put(oldest, key(2), 5); // age 1
        advance(oldest, 1);
        put(oldest, key(3), 5); // age 0
        put(oldest, key(4), 5); // age 0
        put(oldest, key(5), 1);
        assertEquals(-1, depthOf(oldest, key(1)));
        assertEquals(5, depthOf(oldest, key(2)));
        assertEquals(5, depthOf(oldest, key(3)));
        assertEquals(5, depthOf(oldest, key(4)));

        // Equal depth and age: the lowest slot, which is the first one written.
        TranspositionTable lowest = four();
        for (long hi = 1; hi <= 4; hi++) {
            put(lowest, key(hi), 5);
        }
        put(lowest, key(5), 5);
        AtomicLongArray raw = TtBuckets.raw(lowest);
        int base = TtBuckets.bucketBase(lowest, key(1));
        assertEquals(0, TtBuckets.slotOf(raw, base, W4, key(5)), "the newcomer takes slot 0");
        assertEquals(-1, depthOf(lowest, key(1)));
        for (long hi = 2; hi <= 4; hi++) {
            assertEquals(5, depthOf(lowest, key(hi)));
        }
    }

    @Test
    void otherBucketsAreNotTouched() {
        TranspositionTable table = four();
        long elsewhere = TtBuckets.keyInBucket(FOLD + 1, 1);
        put(table, elsewhere, 1);
        for (long hi = 1; hi <= 12; hi++) {
            put(table, key(hi), 5);
        }
        assertEquals(1, depthOf(table, elsewhere));
    }

    // ---- same key ------------------------------------------------------------------------------------------

    @Test
    void aSameKeyUpdateIsInPlaceAndNeverCreatesADuplicate() throws Exception {
        TranspositionTable table = four();
        for (long hi = 1; hi <= 4; hi++) {
            put(table, key(hi), (int) hi);
        }
        AtomicLongArray raw = TtBuckets.raw(table);
        int base = TtBuckets.bucketBase(table, key(1));
        int slot = TtBuckets.slotOf(raw, base, W4, key(3));

        table.store(key(3), Move.NONE, 9, 77, TTBound.LOWER_BOUND);

        assertEquals(1, TtBuckets.copiesOf(raw, base, W4, key(3)));
        assertEquals(slot, TtBuckets.slotOf(raw, base, W4, key(3)), "the entry stays in its slot");
        TranspositionTable.Entry entry = table.probe(key(3));
        assertEquals(9, entry.depth());
        assertEquals(77, entry.score());
        assertEquals(TTBound.LOWER_BOUND, entry.bound());
        for (long hi : new long[] {1, 2, 4}) {
            assertEquals((int) hi, depthOf(table, key(hi)), "the other residents are untouched");
        }
    }

    @Test
    void aSameKeyStoreFollowsTheDepthPreferenceAndARefusalChangesNothing() throws Exception {
        TranspositionTable table = four();
        for (long hi = 1; hi <= 4; hi++) {
            put(table, key(hi), 8);
        }
        AtomicLongArray raw = TtBuckets.raw(table);
        int base = TtBuckets.bucketBase(table, key(1));

        long[] before = TtBuckets.snapshot(raw, base, W4);
        table.store(key(2), Move.NONE, 3, 5, TTBound.EXACT); // fresh and deeper resident: refused
        assertArrayEquals(before, TtBuckets.snapshot(raw, base, W4), "a refused store writes nothing");

        table.store(key(2), Move.NONE, 8, 6, TTBound.EXACT); // equal depth replaces
        assertEquals(6, table.probe(key(2)).score());
        table.store(key(2), Move.NONE, 11, 7, TTBound.EXACT); // deeper replaces
        assertEquals(11, depthOf(table, key(2)));

        advance(table, STALE);
        table.store(key(2), Move.NONE, 1, 8, TTBound.EXACT); // stale resident: replaced whatever its depth
        assertEquals(1, depthOf(table, key(2)));
        assertEquals(8, table.probe(key(2)).score());
        assertEquals(1, TtBuckets.copiesOf(raw, base, W4, key(2)));
    }

    // ---- empty slots and the zero key ----------------------------------------------------------------------

    @Test
    void theZeroKeyIsIgnoredAndEvictsNothing() throws Exception {
        TranspositionTable table = four();
        AtomicLongArray raw = TtBuckets.raw(table);
        int base = TtBuckets.bucketBase(table, 0L);
        for (long hi = 1; hi <= 4; hi++) {
            put(table, TtBuckets.keyInBucket(0, hi), 5); // fold 0: the bucket of the zero key
        }
        long[] before = TtBuckets.snapshot(raw, base, W4);
        table.enableStats();

        table.store(0L, Move.NONE, 30, 1, TTBound.EXACT);

        assertArrayEquals(before, TtBuckets.snapshot(raw, base, W4),
                "no live entry is evicted for a key that cannot be found again");
        assertEquals(TranspositionTable.MISS, table.probeData(0L));
        assertEquals(0, table.getReplacementStats().storeCalls());

        TranspositionTable empty = four();
        empty.store(0L, Move.NONE, 30, 1, TTBound.EXACT);
        assertEquals(0, TtBuckets.occupied(TtBuckets.raw(empty), TtBuckets.bucketBase(empty, 0L), W4));
    }

    /**
     * The zero key is a defined case, not an assumed-impossible one: it is never cached at any width, a probe of it
     * is a miss even when a slot has been written whose derived key is zero, and nothing around it is disturbed.
     */
    @ParameterizedTest
    @ValueSource(ints = {1, 2, 4})
    void theZeroKeyIsNeverCachedAtAnyWidth(int ways) throws Exception {
        TranspositionTable table = TtWays.table(ways, 1);
        AtomicLongArray raw = TtBuckets.raw(table);
        int base = TtBuckets.bucketBase(table, 0L);
        table.enableStats();

        // An empty table: storing the zero key writes nothing and the key is not found.
        table.store(0L, Move.NONE, 30, 1, TTBound.EXACT);
        assertEquals(0, TtBuckets.occupied(raw, base, ways), "nothing was written");
        assertNull(table.probe(0L));
        assertEquals(TranspositionTable.MISS, table.probeData(0L));
        assertEquals(0, table.getReplacementStats().storeCalls(), "a zero key store is not a replacement decision");
        assertEquals(2, table.getProbes(), "each probe of the zero key is still counted");
        assertEquals(0, table.getHits());

        // A full bucket of fold 0, the bucket the zero key maps to: no resident is evicted, none is returned for 0.
        for (long hi = 1; hi <= ways; hi++) {
            put(table, TtBuckets.keyInBucket(0, hi), 5);
        }
        long[] before = TtBuckets.snapshot(raw, base, ways);
        table.store(0L, Move.NONE, 40, 2, TTBound.LOWER_BOUND);
        assertArrayEquals(before, TtBuckets.snapshot(raw, base, ways), "no live entry is evicted");
        assertNull(table.probe(0L));
        for (long hi = 1; hi <= ways; hi++) {
            assertEquals(5, depthOf(table, TtBuckets.keyInBucket(0, hi)), "resident " + hi + " still found");
        }

        // A slot whose check word equals its data word has a derived key of zero: it reads as empty, never as key 0.
        TranspositionTable other = TtWays.table(ways, 1);
        AtomicLongArray otherRaw = TtBuckets.raw(other);
        int otherBase = TtBuckets.bucketBase(other, 0L);
        long word = data(9, 123, (byte) 0);
        otherRaw.set(otherBase + 1, word);
        otherRaw.set(otherBase, word);
        assertEquals(TranspositionTable.MISS, other.probeData(0L), "a derived key of zero is not a hit for key 0");
        assertEquals(0, TtBuckets.occupied(otherRaw, otherBase, ways), "and the slot counts as empty");
    }

    @Test
    void anAllZeroDataWordIsARealEntryAndAnEmptySlotIsNot() throws Exception {
        TranspositionTable table = four();
        long key = key(1);

        assertEquals(TranspositionTable.MISS, table.probeData(key), "a cleared table holds nothing");

        // Depth 0, score 0, move 0, EXACT, generation 0 packs to the data word 0, the check word is the key itself.
        table.store(key, 0, 0, 0, TTBound.EXACT);
        AtomicLongArray raw = TtBuckets.raw(table);
        int base = TtBuckets.bucketBase(table, key);
        assertEquals(0L, TtBuckets.slotData(raw, base, 0));
        assertEquals(0L, table.probeData(key), "a data word of 0 is a hit, not a miss");
        assertEquals(1, TtBuckets.occupied(raw, base, W4));

        put(table, key(2), 0);
        put(table, key(3), 0);
        put(table, key(4), 0);
        assertNotNull(table.probe(key), "three more entries fill the three free slots, not this one");
    }

    // ---- generations ---------------------------------------------------------------------------------------

    @Test
    void anEntryOlderThanHalfTheByteRangeIsStaleNotFresh() {
        TranspositionTable table = four();
        put(table, key(1), 40);
        advance(table, 200); // a signed byte compare reads this entry as brand new (issue #266)
        put(table, key(2), 1);
        put(table, key(3), 2);
        put(table, key(4), 3);

        put(table, key(5), 1);

        assertEquals(-1, depthOf(table, key(1)));
        assertEquals(1, depthOf(table, key(2)));
        assertEquals(2, depthOf(table, key(3)));
        assertEquals(3, depthOf(table, key(4)));
    }

    @Test
    void generationWrapKeepsAgesRight() {
        // Stored at generation 254, now generation 6: distance 8, stale.
        TranspositionTable stale = four();
        advance(stale, 254);
        put(stale, key(1), 40);
        advance(stale, 8);
        put(stale, key(2), 1);
        put(stale, key(3), 2);
        put(stale, key(4), 3);
        put(stale, key(5), 1);
        assertEquals(-1, depthOf(stale, key(1)));
        assertEquals(1, depthOf(stale, key(2)));

        // Stored at generation 255, now generation 0: distance 1, fresh, and deeper than the rest.
        TranspositionTable fresh = four();
        advance(fresh, 255);
        put(fresh, key(1), 40);
        advance(fresh, 1);
        put(fresh, key(2), 1);
        put(fresh, key(3), 2);
        put(fresh, key(4), 3);
        put(fresh, key(5), 1);
        assertEquals(40, depthOf(fresh, key(1)));
        assertEquals(-1, depthOf(fresh, key(2)), "the shallowest fresh resident goes instead");
    }

    // ---- duplicates left by concurrent writers --------------------------------------------------------------

    @Test
    void aProbeResolvesDuplicatesToTheDeepestCopyAndTheLowestSlotOnATie() throws Exception {
        TranspositionTable table = four();
        AtomicLongArray raw = TtBuckets.raw(table);
        long k = key(1);
        int base = TtBuckets.bucketBase(table, k);

        TtBuckets.writeSlot(raw, base, 1, k, data(3, 111, (byte) 0));
        TtBuckets.writeSlot(raw, base, 3, k, data(9, 222, (byte) 0));
        assertEquals(222, table.probe(k).score(), "the deeper copy wins whichever slot it is in");
        assertEquals(9, table.probe(k).depth());

        TtBuckets.writeSlot(raw, base, 1, k, data(6, 1, (byte) 0));
        TtBuckets.writeSlot(raw, base, 3, k, data(6, 2, (byte) 0));
        assertEquals(1, table.probe(k).score(), "equal depth: the lowest slot");
    }

    @Test
    void aStoreRefreshesTheDeepestCopyOnlyAndTheShallowCopyIsAnOrdinaryVictim() throws Exception {
        TranspositionTable table = four();
        AtomicLongArray raw = TtBuckets.raw(table);
        long k = key(1);
        int base = TtBuckets.bucketBase(table, k);
        TtBuckets.writeSlot(raw, base, 0, key(2), data(4, 0, (byte) 0));
        TtBuckets.writeSlot(raw, base, 1, k, data(3, 111, (byte) 0));
        TtBuckets.writeSlot(raw, base, 3, k, data(9, 222, (byte) 0));

        table.store(k, Move.NONE, 12, 333, TTBound.EXACT);
        assertEquals(2, TtBuckets.copiesOf(raw, base, W4, k), "no third copy");
        assertEquals(12, TranspositionTable.depthOf(TtBuckets.slotData(raw, base, 3)), "the deepest copy was refreshed");
        assertEquals(3, TranspositionTable.depthOf(TtBuckets.slotData(raw, base, 1)), "the shallow copy was left alone");

        long[] before = TtBuckets.snapshot(raw, base, W4);
        table.store(k, Move.NONE, 5, 444, TTBound.EXACT); // a fresh deeper copy exists, so the store is refused
        assertArrayEquals(before, TtBuckets.snapshot(raw, base, W4));

        put(table, key(3), 8); // fills the one empty slot
        assertEquals(2, TtBuckets.copiesOf(raw, base, W4, k));
        put(table, key(4), 8); // the weakest fresh slot is now the shallow copy
        assertEquals(1, TtBuckets.copiesOf(raw, base, W4, k), "the duplicate has been absorbed");
        assertEquals(12, depthOf(table, k));
    }

    // ---- counters ------------------------------------------------------------------------------------------

    @Test
    void replacementCountersClassifyEveryStore() {
        TranspositionTable table = four();
        TranspositionTable.ReplacementStats off = table.getReplacementStats();
        assertEquals(new TranspositionTable.ReplacementStats(0, 0, 0, 0, 0, 0, 0), off);

        put(table, key(9), 1); // not counted: stats are off
        assertEquals(0, table.getReplacementStats().storeCalls());

        table.enableStats();
        put(table, key(1), 5); // empty slot
        put(table, key(2), 6); // empty slot
        put(table, key(3), 7); // empty slot
        put(table, key(4), 8); // bucket full: evicts key(9), the shallowest fresh resident, which is shallower
        TranspositionTable.ReplacementStats afterFill = table.getReplacementStats();
        assertEquals(4, afterFill.storeCalls());
        assertEquals(3, afterFill.emptyFills());
        assertEquals(1, afterFill.freshEvictions());
        assertEquals(0, afterFill.freshDeeperEvictions());

        table.resetStats();
        assertEquals(0, table.getReplacementStats().storeCalls());
        put(table, key(1), 9);  // same key, deeper: update
        put(table, key(1), 2);  // same key, fresh and deeper resident: refusal
        put(table, key(5), 3);  // different key over a fresh deeper resident (depth 6): fresh deeper eviction
        put(table, key(6), 20); // different key over a fresh shallower resident (depth 3): fresh eviction
        advance(table, STALE);
        put(table, key(7), 1);  // everything is stale: stale eviction

        TranspositionTable.ReplacementStats stats = table.getReplacementStats();
        assertEquals(5, stats.storeCalls());
        assertEquals(0, stats.emptyFills());
        assertEquals(1, stats.sameKeyUpdates());
        assertEquals(1, stats.sameKeyRefusals());
        assertEquals(1, stats.staleEvictions());
        assertEquals(2, stats.freshEvictions());
        assertEquals(1, stats.freshDeeperEvictions());
        assertEquals(stats.storeCalls(), stats.emptyFills() + stats.sameKeyUpdates() + stats.sameKeyRefusals()
                + stats.staleEvictions() + stats.freshEvictions());

        table.clear();
        assertEquals(0, table.getReplacementStats().storeCalls());
    }

    // ---- model-based comparison ------------------------------------------------------------------------------

    private static final class MSlot {
        long key;
        int depth;
        int score;
        TTBound bound;
        int gen;
    }

    private enum Outcome { EMPTY, UPDATE, REFUSE, STALE, FRESH, FRESH_DEEPER }

    private static long count(Map<Outcome, Integer> tally, Outcome outcome) {
        return tally.getOrDefault(outcome, 0);
    }

    /** The policy of the class comment, written as a comparison of two slots instead of a packed rank. */
    private static final class Model {
        final int ways;
        final Map<Integer, MSlot[]> buckets = new HashMap<>();
        int gen;

        Model(int ways) {
            this.ways = ways;
        }

        MSlot[] bucket(int fold) {
            return buckets.computeIfAbsent(fold, f -> {
                MSlot[] slots = new MSlot[ways];
                for (int i = 0; i < slots.length; i++) {
                    slots[i] = new MSlot();
                }
                return slots;
            });
        }

        int age(MSlot s) {
            return (gen - s.gen) & 0xFF;
        }

        int tier(MSlot s) {
            return s.key == 0 ? 0 : age(s) >= TranspositionTable.AGE_THRESHOLD ? 1 : 2;
        }

        /** True when {@code a} is evicted before {@code b}; false on a tie, so the lowest slot is kept as victim. */
        boolean evictedBefore(MSlot a, MSlot b) {
            int ta = tier(a);
            int tb = tier(b);
            if (ta != tb) {
                return ta < tb;
            }
            if (ta == 0) {
                return false;
            }
            if (ta == 1) {
                return age(a) != age(b) ? age(a) > age(b) : a.depth < b.depth;
            }
            return a.depth != b.depth ? a.depth < b.depth : age(a) > age(b);
        }

        MSlot best(int fold, long key) {
            MSlot found = null;
            for (MSlot s : bucket(fold)) {
                if (s.key == key && (found == null || s.depth > found.depth)) {
                    found = s;
                }
            }
            return found;
        }

        Outcome store(int fold, long key, int depth, int score, TTBound bound) {
            MSlot[] slots = bucket(fold);
            MSlot target;
            Outcome outcome;
            MSlot match = best(fold, key);
            if (match != null) {
                if (!(age(match) >= TranspositionTable.AGE_THRESHOLD || depth >= match.depth)) {
                    return Outcome.REFUSE;
                }
                target = match;
                outcome = Outcome.UPDATE;
            } else {
                target = slots[0];
                for (int i = 1; i < slots.length; i++) {
                    if (evictedBefore(slots[i], target)) {
                        target = slots[i];
                    }
                }
                int tier = tier(target);
                outcome = tier == 0 ? Outcome.EMPTY
                        : tier == 1 ? Outcome.STALE
                        : target.depth > depth ? Outcome.FRESH_DEEPER : Outcome.FRESH;
            }
            target.key = key;
            target.depth = depth;
            target.score = score;
            target.bound = bound;
            target.gen = gen;
            return outcome;
        }
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 4})
    void theTableAgreesWithAnIndependentModelOfThePolicyOnRandomOperations(int ways) throws Exception {
        final int[] folds = {1, 2, 3};
        final int keysPerFold = 9; // nine keys for at most four slots: constant pressure
        final TTBound[] bounds = TTBound.values();

        for (long seed : new long[] {1L, 2L, 3L}) {
            TranspositionTable table = TtWays.table(ways, 1);
            table.enableStats();
            Model model = new Model(ways);
            Random random = new Random(seed);
            AtomicLongArray raw = TtBuckets.raw(table);
            Map<Outcome, Integer> tally = new HashMap<>();
            int stores = 0;

            for (int op = 0; op < 30_000; op++) {
                final int opIndex = op;
                final long seedValue = seed;
                Supplier<String> where = () -> "ways " + ways + " seed " + seedValue + " op " + opIndex;
                if (random.nextInt(100) < 12) {
                    int by = random.nextInt(10) == 0 ? 100 + random.nextInt(60) : 1 + random.nextInt(6);
                    advance(table, by);
                    model.gen = (model.gen + by) & 0xFF;
                } else {
                    int fold = folds[random.nextInt(folds.length)];
                    long key = TtBuckets.keyInBucket(fold, 1 + random.nextInt(keysPerFold));
                    int depth = random.nextInt(31);
                    int score = random.nextInt(1 << 20) - (1 << 19);
                    TTBound bound = bounds[random.nextInt(bounds.length)];
                    table.store(key, Move.NONE, depth, score, bound);
                    Outcome outcome = model.store(fold, key, depth, score, bound);
                    tally.merge(outcome, 1, Integer::sum);
                    stores++;
                }

                for (int fold : folds) {
                    int base = TtBuckets.bucketBase(table, TtBuckets.keyInBucket(fold, 1));
                    MSlot[] slots = model.bucket(fold);
                    for (int s = 0; s < ways; s++) {
                        assertEquals(slots[s].key, TtBuckets.slotKey(raw, base, s), where);
                        if (slots[s].key != 0) {
                            long word = TtBuckets.slotData(raw, base, s);
                            assertEquals(slots[s].depth, TranspositionTable.depthOf(word), where);
                            assertEquals(slots[s].score, TranspositionTable.scoreOf(word), where);
                            assertEquals(slots[s].bound, TranspositionTable.boundOf(word), where);
                            assertEquals(slots[s].gen, (int) (word & 0xFF), where);
                        }
                    }
                    for (int h = 1; h <= keysPerFold; h++) {
                        long key = TtBuckets.keyInBucket(fold, h);
                        MSlot expected = model.best(fold, key);
                        TranspositionTable.Entry entry = table.probe(key);
                        if (expected == null) {
                            assertNull(entry, where);
                        } else {
                            assertNotNull(entry, where);
                            assertEquals(expected.depth, entry.depth(), where);
                            assertEquals(expected.score, entry.score(), where);
                        }
                    }
                }
            }

            TranspositionTable.ReplacementStats stats = table.getReplacementStats();
            String run = "ways " + ways + " seed " + seed;
            assertEquals((long) stores, stats.storeCalls(), run);
            assertEquals(count(tally, Outcome.EMPTY), stats.emptyFills(), run);
            assertEquals(count(tally, Outcome.UPDATE), stats.sameKeyUpdates(), run);
            assertEquals(count(tally, Outcome.REFUSE), stats.sameKeyRefusals(), run);
            assertEquals(count(tally, Outcome.STALE), stats.staleEvictions(), run);
            assertEquals(count(tally, Outcome.FRESH) + count(tally, Outcome.FRESH_DEEPER),
                    stats.freshEvictions(), run);
            assertEquals(count(tally, Outcome.FRESH_DEEPER), stats.freshDeeperEvictions(), run);
            assertTrue(count(tally, Outcome.STALE) > 0 && count(tally, Outcome.FRESH_DEEPER) > 0
                            && count(tally, Outcome.REFUSE) > 0,
                    "the run must exercise stale, fresh deeper and refused stores, or the comparison proves little: "
                            + run);
        }
    }

    // ---- the one-way table is the direct-mapped table --------------------------------------------------------

    /** The direct-mapped table this work replaces, transcribed from the code before the buckets, on a plain array. */
    private static final class LegacyDirectMapped {
        final long[] words;
        final int mask;
        byte generation;

        LegacyDirectMapped(int entries) {
            words = new long[entries * 2];
            mask = entries - 1;
        }

        void advance(int n) {
            generation = (byte) (generation + n);
        }

        private int indexFor(long key) {
            return (int) (key ^ (key >>> 32)) & mask;
        }

        long probeData(long key) {
            int idx = indexFor(key);
            long derivedKey = words[idx * 2] ^ words[idx * 2 + 1];
            return derivedKey != 0L && derivedKey == key ? words[idx * 2 + 1] : TranspositionTable.MISS;
        }

        void store(long key, int bestMove, int depth, int score, TTBound bound) {
            int idx = indexFor(key);
            long existingData = words[idx * 2 + 1];
            long existingKey = words[idx * 2] ^ existingData;
            boolean replace;
            if (existingKey == 0L || existingKey != key) {
                replace = true;
            } else {
                byte existingGen = (byte) (existingData & 0xFF);
                int existingDepth = (int) ((existingData >>> 10) & 0xFF);
                replace = TranspositionTable.ageOf(generation, existingGen) >= TranspositionTable.AGE_THRESHOLD
                        || depth >= existingDepth;
            }
            if (replace) {
                long newData = TranspositionTable.pack(score, bestMove, depth, bound, generation);
                words[idx * 2 + 1] = newData;
                words[idx * 2] = key ^ newData;
            }
        }

        int hashfull() {
            int len = words.length / 2;
            int sampleSize = Math.min(1000, len);
            int stride = Math.max(1, len / sampleSize);
            int recent = 0;
            for (int i = 0; i < sampleSize; i++) {
                if (words[i * stride * 2] != 0L) {
                    byte entryGen = (byte) (words[i * stride * 2 + 1] & 0xFF);
                    if (TranspositionTable.ageOf(generation, entryGen) < TranspositionTable.AGE_THRESHOLD) {
                        recent++;
                    }
                }
            }
            return recent * 1000 / sampleSize;
        }
    }

    @Test
    void theOneWayTableEqualsTheDirectMappedTableWordForWord() throws Exception {
        TranspositionTable table = TtWays.table(1, 1);
        AtomicLongArray raw = TtBuckets.raw(table);
        LegacyDirectMapped legacy = new LegacyDirectMapped(table.getEntryCount());
        TTBound[] bounds = TTBound.values();
        Random random = new Random(7);
        int[] folds = {1, 2, 3, 4}; // four slots of the table, nine keys on each

        // Colliding keys with every kind of same-key and different-key store, and generation steps.
        for (int op = 0; op < 60_000; op++) {
            final int opIndex = op;
            Supplier<String> where = () -> "op " + opIndex;
            if (random.nextInt(100) < 10) {
                int by = random.nextInt(10) == 0 ? 100 + random.nextInt(60) : 1 + random.nextInt(6);
                advance(table, by);
                legacy.advance(by);
            } else {
                long key = TtBuckets.keyInBucket(folds[random.nextInt(folds.length)], 1 + random.nextInt(9));
                int depth = random.nextInt(31);
                int score = random.nextInt(1 << 20) - (1 << 19);
                TTBound bound = bounds[random.nextInt(bounds.length)];
                table.store(key, Move.NONE, depth, score, bound);
                legacy.store(key, Move.NONE, depth, score, bound);
            }
            for (int fold : folds) {
                long probed = TtBuckets.keyInBucket(fold, 1);
                int base = TtBuckets.bucketBase(table, probed);
                assertEquals(legacy.words[base], raw.get(base), where);
                assertEquals(legacy.words[base + 1], raw.get(base + 1), where);
                for (int h = 1; h <= 9; h++) {
                    long key = TtBuckets.keyInBucket(fold, h);
                    assertEquals(legacy.probeData(key), table.probeData(key), where);
                }
            }
        }

        // Spread keys over the whole table, then compare every word and the hashfull sample.
        for (int i = 0; i < 300_000; i++) {
            long key = random.nextLong() | 1L;
            int depth = random.nextInt(41);
            int score = random.nextInt(1 << 20) - (1 << 19);
            TTBound bound = bounds[random.nextInt(bounds.length)];
            if (i % 50_000 == 49_999) {
                advance(table, 3);
                legacy.advance(3);
            }
            table.store(key, Move.NONE, depth, score, bound);
            legacy.store(key, Move.NONE, depth, score, bound);
        }
        assertArrayEquals(legacy.words, TtBuckets.snapshot(raw, 0, table.getEntryCount()));
        assertEquals(legacy.hashfull(), table.hashfull());
    }

    @Test
    void widthsAgreeWhileNoBucketHoldsMoreKeysThanItHasSlots() {
        TTBound[] bounds = TTBound.values();
        for (int keysPerFold : new int[] {1, 2}) {
            // One key per bucket: every width agrees. Two keys per bucket: widths 2 and 4 agree.
            TranspositionTable[] tables = keysPerFold == 1
                    ? new TranspositionTable[] {TtWays.table(1, 1), TtWays.table(2, 1), TtWays.table(4, 1)}
                    : new TranspositionTable[] {TtWays.table(2, 1), TtWays.table(4, 1)};
            Random random = new Random(11 + keysPerFold);
            for (int op = 0; op < 20_000; op++) {
                final int opIndex = op;
                final int keys = keysPerFold;
                Supplier<String> where = () -> "keys per bucket " + keys + " op " + opIndex;
                if (random.nextInt(100) < 10) {
                    int by = random.nextInt(10) == 0 ? 100 + random.nextInt(60) : 1 + random.nextInt(6);
                    for (TranspositionTable table : tables) {
                        advance(table, by);
                    }
                } else {
                    long key = TtBuckets.keyInBucket(1 + random.nextInt(8), 1 + random.nextInt(keysPerFold));
                    int depth = random.nextInt(31);
                    int score = random.nextInt(1 << 20) - (1 << 19);
                    TTBound bound = bounds[random.nextInt(bounds.length)];
                    for (TranspositionTable table : tables) {
                        table.store(key, Move.NONE, depth, score, bound);
                    }
                }
                for (int fold = 1; fold <= 8; fold++) {
                    for (int h = 1; h <= keysPerFold; h++) {
                        long key = TtBuckets.keyInBucket(fold, h);
                        long expected = tables[0].probeData(key);
                        for (int t = 1; t < tables.length; t++) {
                            assertEquals(expected, tables[t].probeData(key), where);
                        }
                    }
                }
            }
        }
    }

    // ---- concurrency -----------------------------------------------------------------------------------------

    /** A 29-bit payload derived from the whole key, so a hit whose score is not this value belongs to another key. */
    private static int payload(long key) {
        return (int) ((key * 0x9E37_79B9_7F4A_7C15L) >>> 35);
    }

    @ParameterizedTest
    @ValueSource(ints = {1, 2, 4})
    void concurrentWritersOfTheSameKeysNeverYieldAForeignEntryAndTheQuiescentStateResolvesDeterministically(int ways)
            throws Exception {
        TranspositionTable table = TtWays.table(ways, 1);
        int threads = 6;
        int iterations = 40_000;
        long[] pool = new long[12]; // two buckets, six keys each: the slots are always contended
        for (int i = 0; i < pool.length; i++) {
            pool[i] = TtBuckets.keyInBucket(1 + i % 2, 1 + i / 2);
        }
        AtomicReference<String> failure = new AtomicReference<>();
        ExecutorService executor = Executors.newFixedThreadPool(threads);
        try {
            List<Future<?>> futures = new ArrayList<>();
            for (int t = 0; t < threads; t++) {
                final int threadId = t;
                futures.add(executor.submit(() -> {
                    Random random = new Random(threadId);
                    for (int i = 0; i < iterations && failure.get() == null; i++) {
                        long key = pool[random.nextInt(pool.length)];
                        if (threadId == 0 && i % 4_000 == 0) {
                            table.incrementGeneration(); // lets stale victims occur during the run
                        }
                        if ((i & 1) == 0) {
                            table.store(key, Move.NONE, random.nextInt(20), payload(key), TTBound.EXACT);
                        } else {
                            TranspositionTable.Entry entry = table.probe(key);
                            if (entry != null && entry.score() != payload(key)) {
                                failure.compareAndSet(null, "foreign entry for key " + key + ": score "
                                        + entry.score() + " expected " + payload(key));
                            }
                        }
                    }
                }));
            }
            for (Future<?> future : futures) {
                future.get(120, TimeUnit.SECONDS);
            }
        } finally {
            executor.shutdownNow();
        }
        assertNull(failure.get());

        // Quiescent: whatever interleaving produced the bucket, the probe is the deepest valid copy, lowest slot first.
        AtomicLongArray raw = TtBuckets.raw(table);
        for (long key : pool) {
            int base = TtBuckets.bucketBase(table, key);
            int bestSlot = -1;
            int bestDepth = -1;
            for (int s = 0; s < ways; s++) {
                if (TtBuckets.slotKey(raw, base, s) == key) {
                    int depth = TranspositionTable.depthOf(TtBuckets.slotData(raw, base, s));
                    if (depth > bestDepth) {
                        bestDepth = depth;
                        bestSlot = s;
                    }
                }
            }
            if (bestSlot < 0) {
                assertEquals(TranspositionTable.MISS, table.probeData(key), "key " + key);
            } else {
                assertEquals(TtBuckets.slotData(raw, base, bestSlot), table.probeData(key), "key " + key);
                assertEquals(payload(key), TranspositionTable.scoreOf(table.probeData(key)), "key " + key);
            }
        }
    }
}
