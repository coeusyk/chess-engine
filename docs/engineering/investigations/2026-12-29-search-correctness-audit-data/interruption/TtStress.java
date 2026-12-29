import coeusyk.game.chess.core.search.TranspositionTable;
import coeusyk.game.chess.core.search.TTBound;

public class TtStress {
    static int scoreOf(long key, int v) { return (int) ((key * 0x9E3779B97F4A7C15L + v) >>> 44) - (1 << 19); }
    static int moveOf(long key, int v) { return (int) ((key * 31 + v) & 0x7FFF); }
    public static void main(String[] args) throws Exception {
        TranspositionTable tt = new TranspositionTable(1);
        long[] keys = new long[64];
        java.util.Random r = new java.util.Random(1);
        for (int i = 0; i < keys.length; i++) keys[i] = (r.nextLong() & ~0xFFFFFFFFL) | (i % 4); // 4 slots' worth
        for (int i = 0; i < keys.length; i++) keys[i] ^= keys[i] >>> 32 & 0xFFFF;
        long[] hits = new long[8]; long[] bad = new long[8];
        Thread[] ts = new Thread[4];
        long end = System.nanoTime() + 20_000_000_000L;
        for (int t = 0; t < ts.length; t++) {
            int id = t;
            ts[t] = new Thread(() -> {
                java.util.SplittableRandom rr = new java.util.SplittableRandom(id);
                while (System.nanoTime() < end) {
                    for (int it = 0; it < 10000; it++) {
                        long key = keys[rr.nextInt(keys.length)];
                        int v = rr.nextInt(50);
                        if (rr.nextBoolean()) tt.store(key, moveOf(key, v), v, scoreOf(key, v), TTBound.values()[v % 3]);
                        else {
                            long d = tt.probeData(key);
                            if (d != TranspositionTable.MISS) {
                                hits[id]++;
                                int dv = TranspositionTable.depthOf(d);
                                if (TranspositionTable.scoreOf(d) != scoreOf(key, dv) || TranspositionTable.bestMoveOf(d) != moveOf(key, dv)
                                        || TranspositionTable.boundOf(d) != TTBound.values()[dv % 3]) bad[id]++;
                            }
                        }
                    }
                }
            });
            ts[t].start();
        }
        for (Thread t : ts) t.join();
        System.out.println("hits=" + java.util.stream.LongStream.of(hits).sum() + " inconsistent=" + java.util.stream.LongStream.of(bad).sum());
    }
}
