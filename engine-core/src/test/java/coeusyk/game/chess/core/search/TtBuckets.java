package coeusyk.game.chess.core.search;

import java.lang.reflect.Field;
import java.util.concurrent.atomic.AtomicLongArray;

/**
 * Test-only view of the bucket layout of {@link TranspositionTable}: slot {@code s} of bucket {@code b} is the pair
 * of longs {@code 2 * ways * b + 2s} (check word, {@code key ^ data}) and the one after it (data word). Everything
 * here reads or writes the raw array, so tests can build states the public API would not reach on its own, such as
 * the duplicate left by two concurrent writers, or a torn pairing of two stores. The width is passed in by the caller
 * where a method walks the slots of a bucket.
 */
final class TtBuckets {

    private TtBuckets() {
    }

    static AtomicLongArray raw(TranspositionTable table) throws Exception {
        Field field = TranspositionTable.class.getDeclaredField("table");
        field.setAccessible(true);
        return (AtomicLongArray) field.get(table);
    }

    /** Index of the first long of the bucket of {@code key}: the fold of the old slot index, masked to buckets. */
    static int bucketBase(TranspositionTable table, long key) {
        int ways = table.ways();
        int buckets = table.getEntryCount() / ways;
        return (((int) (key ^ (key >>> 32))) & (buckets - 1)) * ways * 2;
    }

    /**
     * A non-zero key whose bucket is the one of {@code fold} (use a small positive value) and which differs from
     * every other {@code hi}. The table folds a key as {@code (int) (key ^ (key >>> 32))}, which here is
     * {@code fold} whatever {@code hi} is, so equal folds share a bucket at any table size and any width.
     */
    static long keyInBucket(int fold, long hi) {
        return (hi << 32) | ((fold ^ hi) & 0xFFFF_FFFFL);
    }

    static long slotKey(AtomicLongArray raw, int base, int slot) {
        return raw.get(base + 2 * slot) ^ raw.get(base + 2 * slot + 1);
    }

    static long slotData(AtomicLongArray raw, int base, int slot) {
        return raw.get(base + 2 * slot + 1);
    }

    static void writeSlot(AtomicLongArray raw, int base, int slot, long key, long data) {
        raw.set(base + 2 * slot + 1, data);
        raw.set(base + 2 * slot, key ^ data);
    }

    /** Number of slots of the bucket whose derived key is {@code key}. */
    static int copiesOf(AtomicLongArray raw, int base, int ways, long key) {
        int copies = 0;
        for (int s = 0; s < ways; s++) {
            if (slotKey(raw, base, s) == key) {
                copies++;
            }
        }
        return copies;
    }

    /** Slot holding {@code key}, the lowest index if there are several, or -1. */
    static int slotOf(AtomicLongArray raw, int base, int ways, long key) {
        for (int s = 0; s < ways; s++) {
            if (slotKey(raw, base, s) == key) {
                return s;
            }
        }
        return -1;
    }

    static int occupied(AtomicLongArray raw, int base, int ways) {
        int n = 0;
        for (int s = 0; s < ways; s++) {
            if (slotKey(raw, base, s) != 0L) {
                n++;
            }
        }
        return n;
    }

    /** The {@code 2 * ways} longs of the bucket, to compare before and after a store. */
    static long[] snapshot(AtomicLongArray raw, int base, int ways) {
        long[] words = new long[ways * 2];
        for (int i = 0; i < words.length; i++) {
            words[i] = raw.get(base + i);
        }
        return words;
    }
}
