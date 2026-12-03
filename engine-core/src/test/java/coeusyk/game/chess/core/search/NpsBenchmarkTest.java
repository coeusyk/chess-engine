package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import java.util.Locale;

import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Fixed-depth NPS benchmark.
 *
 * <p>Excluded from the standard test suite — skips unless {@code -Dbenchmark.enabled=true}.
 * Run with:
 * <pre>
 *   .\mvnw.cmd test -pl engine-core -Dgroups=benchmark -Dbenchmark.enabled=true
 * </pre>
 *
 * <p>Methodology: 5 warmup rounds (shared Searcher) per position to prime JIT and TT,
 * then 10 measurement rounds (fresh Searcher each) to exclude TT/killer carry-over.
 * Matches the BenchMain protocol in engine-uci so numbers are directly comparable.
 *
 * <p>Depth is configurable via {@code -Dbenchmark.depth=N} (default: 10).
 *
 * <p>Baseline (Phase 10, depth 10, 4-position aggregate): 232,906 NPS (CI gate: 200,000)
 */
@Tag("benchmark")
class NpsBenchmarkTest {

    private static final int    BENCH_DEPTH    = Integer.getInteger("benchmark.depth", 10);
    private static final int    WARMUP_ROUNDS  = 5;
    private static final int    MEASURE_ROUNDS = 10;
    private static final int    BENCH_HASH_MB  = 16;

    // -Dnps.rfp=off runs the benchmark with reverse futility pruning disabled. The NPS gate floors
    // (301,116 native, 152,000 on the CI runner) were calibrated before RFP existed. RFP removes the
    // cheapest nodes, so nodes per second falls while time to depth improves, and the two are not
    // comparable. The gate therefore runs RFP off, and time to depth is measured separately on the
    // production jar (#351, #360).
    private static final boolean RFP_ENABLED = !"off".equalsIgnoreCase(System.getProperty("nps.rfp", "on"));

    private static Searcher newSearcher() {
        Searcher searcher = new Searcher();
        searcher.setReverseFutilityEnabledForTesting(RFP_ENABLED);
        return searcher;
    }

    private static final String[] POSITION_NAMES = {
        "startpos",
        "kiwipete",
        "cpw-pos3",
        "cpw-pos4",
        "cpw-pos5",
        "cpw-pos6"
    };

    private static final String[] POSITION_FENS = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NpPP/RNBQK2R w KQ - 1 8",
        "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/p1NP1N2/1PP1QPPP/R4RK1 w - - 0 10"
    };

    @Test
    void aggregateNps() {
        Assumptions.assumeTrue(
            Boolean.getBoolean("benchmark.enabled"),
            "Set -Dbenchmark.enabled=true to run NPS benchmark"
        );

        System.out.printf(Locale.US,
            "[NpsBenchmark] depth=%d  warmup=%d  rounds=%d  rfp=%s%n",
            BENCH_DEPTH, WARMUP_ROUNDS, MEASURE_ROUNDS, RFP_ENABLED ? "on" : "off");
        System.out.println();
        System.out.printf(Locale.US, "%-12s | %5s | %12s | %9s | %15s%n",
            "Position", "Round", "Nodes", "Time(ms)", "NPS");
        System.out.println("-------------|-------|--------------|-----------|----------------");

        long[] positionMeanNps = new long[POSITION_FENS.length];
        long searchNanos = 0;
        long searchNodes = 0;
        long quiescenceNodes = 0;
        int minReachedDepth = Integer.MAX_VALUE;
        int maxReachedDepth = 0;

        for (int p = 0; p < POSITION_FENS.length; p++) {
            String posName = POSITION_NAMES[p];
            String fen     = POSITION_FENS[p];

            // Warmup: shared Searcher primes JIT and TT — discarded
            Searcher warmupSearcher = newSearcher();
            warmupSearcher.setTranspositionTableSizeMb(BENCH_HASH_MB);
            for (int w = 0; w < WARMUP_ROUNDS; w++) {
                Board b = new Board(fen);
                b.setSearchMode(true);
                warmupSearcher.searchDepth(b, BENCH_DEPTH);
            }

            // Measurement: fresh Searcher each round (zero TT/killers/history carry-over)
            long[] roundNps = new long[MEASURE_ROUNDS];
            for (int r = 0; r < MEASURE_ROUNDS; r++) {
                Searcher searcher = newSearcher();
                searcher.setTranspositionTableSizeMb(BENCH_HASH_MB);
                Board board = new Board(fen);
                board.setSearchMode(true);

                long t0     = System.nanoTime();
                SearchResult result = searcher.searchDepth(board, BENCH_DEPTH);
                long nanos  = System.nanoTime() - t0;
                long ms     = Math.max(1L, nanos / 1_000_000L);
                long nodes  = result.nodesVisited();
                long nps    = nodes * 1_000L / ms;
                searchNanos += nanos;
                searchNodes += nodes;
                quiescenceNodes += result.quiescenceNodes();
                minReachedDepth = Math.min(minReachedDepth, result.depthReached());
                maxReachedDepth = Math.max(maxReachedDepth, result.depthReached());

                roundNps[r] = nps;
                System.out.printf(Locale.US, "%-12s | %5d | %12d | %9d | %,15d%n",
                    posName, r + 1, nodes, ms, nps);
            }

            // Per-position mean and stddev
            long sum = 0;
            for (long v : roundNps) sum += v;
            long mean = sum / MEASURE_ROUNDS;
            long sumSq = 0;
            for (long v : roundNps) { long d = v - mean; sumSq += d * d; }
            long stddev = (long) Math.sqrt((double) sumSq / MEASURE_ROUNDS);

            positionMeanNps[p] = mean;
            System.out.printf(Locale.US, "%-12s | %-5s |              |           | %,15d +/- %,d%n",
                posName, "MEAN", mean, stddev);
            System.out.println();
        }

        // Aggregate across all positions
        long aggSum = 0;
        for (long m : positionMeanNps) aggSum += m;
        long aggMean = aggSum / POSITION_FENS.length;
        long aggSumSq = 0;
        for (long m : positionMeanNps) { long d = m - aggMean; aggSumSq += d * d; }
        long aggStddev = (long) Math.sqrt((double) aggSumSq / POSITION_FENS.length);

        System.out.printf(Locale.US,
            "[NpsBenchmark] AGGREGATE MEAN NPS: %,d  +/- %,d%n", aggMean, aggStddev);
        System.out.printf(Locale.US, "[NpsBenchmark] Search-only: %d ns | nodes=%d | qnodes=%d | reached-depth=%d..%d | nps=%d%n",
            searchNanos, searchNodes, quiescenceNodes, minReachedDepth, maxReachedDepth,
            (long) (searchNodes * 1_000_000_000.0 / Math.max(1L, searchNanos)));

        // TT statistics: run all 4 positions once more through a dedicated Searcher
        // so that TT stats reflect a realistic cross-position end-of-benchmark state.
        // Pawn-hash stats are collected in the same pass.
        System.out.println();
        System.out.println("[NpsBenchmark] TT + Pawn-hash Statistics (single pass over all positions at depth " + BENCH_DEPTH + ")");
        Searcher statsSearcher = newSearcher();
        statsSearcher.setTranspositionTableSizeMb(BENCH_HASH_MB);
        statsSearcher.enableTTStats();     // must be called before any search
        statsSearcher.enablePawnHashStats();  // must be called before any search
        for (String fen : POSITION_FENS) {
            Board b = new Board(fen);
            b.setSearchMode(true);
            statsSearcher.searchDepth(b, BENCH_DEPTH);
        }
        TranspositionTable.TTStats ttStats = statsSearcher.getTranspositionTableStats();
        System.out.printf(Locale.US,
            "[NpsBenchmark] TT hashfull:       %d/1000%n", ttStats.hashfull());
        System.out.printf(Locale.US,
            "[NpsBenchmark] TT hit rate:       %.1f%%  (%d / %d probes)%n",
            ttStats.hitRate() * 100.0, ttStats.hits(), ttStats.probes());
        double pawnHitRate = statsSearcher.getPawnHashHitRate();
        System.out.printf(Locale.US,
            "[NpsBenchmark] Pawn hash hit rate: %.1f%%%n", pawnHitRate * 100.0);

        // Pawn-hash gate: ≥85% hit rate is expected on standard positions at depth 10.
        assertTrue(pawnHitRate >= 0.85, String.format(Locale.US,
            "[NpsBenchmark] REGRESSION: pawn hash hit rate %.1f%% < 85%%. " +
            "Pawn table may be too small or hash collisions excessive.",
            pawnHitRate * 100.0));

        // D-4: multi-size pawn hash sweep — find which size achieves ≥92% hit rate.
        System.out.println();
        System.out.println("[NpsBenchmark] Pawn-hash multi-size sweep (finding size for ≥92% hit rate):");
        int[] pawnHashSizesMb = {1, 2, 4};
        boolean foundNinetyTwo = false;
        for (int mb : pawnHashSizesMb) {
            Searcher sizeSearcher = newSearcher();
            sizeSearcher.setTranspositionTableSizeMb(BENCH_HASH_MB);
            sizeSearcher.setPawnHashSizeMb(mb);
            sizeSearcher.enablePawnHashStats();
            for (String fen2 : POSITION_FENS) {
                Board b2 = new Board(fen2);
                b2.setSearchMode(true);
                sizeSearcher.searchDepth(b2, BENCH_DEPTH);
            }
            double rate = sizeSearcher.getPawnHashHitRate();
            System.out.printf(Locale.US,
                "[NpsBenchmark] Pawn hash %d MB: hit rate = %.1f%%%s%n",
                mb, rate * 100.0, rate >= 0.92 ? "  [>=92% ✓]" : "");
            if (rate >= 0.92) foundNinetyTwo = true;
        }
        assertTrue(foundNinetyTwo,
            "[NpsBenchmark] D-4: no pawn hash size in {1,2,4} MB achieved >=92% hit rate.");

        // Regression gate: if nps.baseline is set, require aggMean >= baseline * (1 - nps.threshold).
        long npsBaseline = Long.getLong("nps.baseline", 0L);
        if (npsBaseline > 0) {
            double threshold = Double.parseDouble(System.getProperty("nps.threshold", "0.05"));
            long minRequired = (long) (npsBaseline * (1.0 - threshold));
            assertTrue(aggMean >= minRequired, String.format(Locale.US,
                "[NpsBenchmark] REGRESSION: aggregate NPS %,d < %,d (%.0f%% of baseline %,d)",
                aggMean, minRequired, (1.0 - threshold) * 100, npsBaseline));
        }
    }
}
