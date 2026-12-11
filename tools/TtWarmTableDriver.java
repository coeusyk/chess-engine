import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.NodeAccounting;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * Warm and cold transposition table driver for the bucket width experiment (branch perf/tt-four-way-bucket).
 * It adapts the conventions of ReleaseComparisonHarness (source launcher, one TSV on stdout, a CONFIG line on stderr)
 * and adds what that harness lacks: a table that outlives a search, per search deltas of the table counters, and the
 * replacement counters of the table. It changes nothing in the engine and reads only public counters.
 *
 * Usage: java --add-modules jdk.incubator.vector -cp ENGINE.jar [-Dvex.tt.ways=N]
 *        [-Dvex.nodeAccounting=true | -Dttdriver.timing=true] tools/TtWarmTableDriver.java FENS cold|warm DEPTH HASH_MB
 *        [PASSES]
 *
 * Two kinds of run, never mixed. A counter run (the default) enables the table counters (enableStats) and may enable
 * the node accounting; it reports the counters and its elapsed_ns is not a timing result. A timing run
 * (-Dttdriver.timing=true) enables neither: the table statistics stay off, the node accounting must be off (the driver
 * stops with an error if -Dvex.nodeAccounting is set), the per node search instrumentation is switched off, and the
 * counter columns are -1. The CONFIG line states which kind ran and the settings in force, so a recorded run can be
 * checked. Only timing runs may be used for time to depth.
 *
 * FENS is a text file, one FEN per line. A blank line ends a sequence (a game, or a block of related positions).
 * A file with no blank line is one sequence.
 *
 * Modes:
 *   cold  a fresh table for every search. This is the bench condition (empty table, no carry over).
 *   warm  one table per sequence, kept across its searches and across PASSES passes over the sequence (default 1).
 *         The generation is advanced before every search, as the UCI front end does for every go, so stale entries
 *         from earlier searches age exactly as they do in play. A new sequence starts with a cleared table.
 *
 * Output (TSV, one row per search):
 *   mode hash_mb ways seq pass index depth nodes qnodes tt_cutoffs probes hits hashfull
 *   store_calls empty_fills same_key_updates same_key_refusals stale_evictions fresh_evictions fresh_deeper_evictions
 *   acct_tt_cuts elapsed_ns
 * Depth qualified hits are tt_cutoffs: a cutoff needs an entry whose depth and bound satisfy the node.
 * probes, hits and every store counter are the counts of that search alone (the searcher resets the table counters
 * when a search starts; the entries themselves are kept). tt_cutoffs is SearchResult.ttHits (an entry whose
 * depth and bound allowed the node to return). hits counts every key match, so (hits - tt_cutoffs) counts the matches
 * that gave only a move or a bound that did not cut: an upper bound on useful move ordering hits, because a hit also
 * feeds other uses. The driver cannot count move ordering hits exactly without a change in the search, which the
 * experiment does not make. acct_tt_cuts is the node accounting counter of the same event and is 0 unless
 * -Dvex.nodeAccounting=true was set. That flag adds counters to the search, so a timing run leaves it off and a
 * counter run turns it on: the two are separate runs and elapsed_ns of a counter run is not a time to depth result.
 * hashfull is the table's sample after the search, in per mille of slots in use, fresh entries only.
 */
public class TtWarmTableDriver {
    public static void main(String[] args) throws Exception {
        if (args.length < 4) {
            System.err.println("usage: TtWarmTableDriver FENS cold|warm DEPTH HASH_MB [PASSES]");
            System.exit(2);
        }
        List<List<String>> sequences = readSequences(Path.of(args[0]));
        String mode = args[1];
        if (!mode.equals("cold") && !mode.equals("warm")) {
            throw new IllegalArgumentException("mode must be cold or warm, was " + mode);
        }
        int depth = Integer.parseInt(args[2]);
        int hashMb = Integer.parseInt(args[3]);
        int passes = args.length > 4 ? Integer.parseInt(args[4]) : 1;
        if (mode.equals("cold")) {
            passes = 1;
        }

        boolean timing = Boolean.getBoolean("ttdriver.timing");
        stats = !timing;
        if (timing && Board.NODE_ACCOUNTING) {
            throw new IllegalStateException("a timing run needs node accounting off: remove -Dvex.nodeAccounting");
        }
        java.lang.reflect.Field waysField = TranspositionTable.class.getDeclaredField("WAYS");
        waysField.setAccessible(true);
        int ways = waysField.getInt(null);
        int positions = sequences.stream().mapToInt(List::size).sum();
        System.err.println("CONFIG run=" + (timing ? "timing" : "counter") + " mode=" + mode + " depth=" + depth
                + " hash_mb=" + hashMb + " ways=" + ways + " sequences=" + sequences.size()
                + " positions=" + positions + " passes=" + passes + " threads=1 contempt=0"
                + " tt_stats=" + (stats ? "on" : "off") + " node_accounting=" + (Board.NODE_ACCOUNTING ? "on" : "off")
                + " instrumentation=off");

        System.out.println("mode\thash_mb\tways\tseq\tpass\tindex\tdepth\tnodes\tqnodes\ttt_cutoffs\tprobes\thits\thashfull"
                + "\tstore_calls\tempty_fills\tsame_key_updates\tsame_key_refusals\tstale_evictions\tfresh_evictions"
                + "\tfresh_deeper_evictions\tacct_tt_cuts\telapsed_ns");

        long totalNodes = 0;
        long totalNanos = 0;
        long mateEnds = 0;
        for (int seq = 0; seq < sequences.size(); seq++) {
            List<String> fens = sequences.get(seq);
            TranspositionTable table = newTable(hashMb);
            Searcher searcher = newSearcher(table);
            for (int pass = 0; pass < passes; pass++) {
                for (int i = 0; i < fens.size(); i++) {
                    if (mode.equals("cold")) {
                        table = newTable(hashMb);
                        searcher = newSearcher(table);
                    }
                    table.incrementGeneration();
                    Board board = new Board(fens.get(i));
                    board.setSearchMode(true);
                    long start = System.nanoTime();
                    SearchResult result = searcher.searchDepth(board, depth);
                    long elapsed = System.nanoTime() - start;
                    // A search that finds a forced mate stops before the requested depth by design, so a mate range
                    // score with a shallower depth is a complete search. Any other early end, or an abort, is not.
                    boolean mateEnd = result.depthReached() < depth && Math.abs(result.scoreCp()) >= MATE_SCORE - MAX_PLY;
                    if (result.aborted() || (result.depthReached() != depth && !mateEnd)) {
                        throw new AssertionError("Incomplete search at sequence " + seq + " index " + i);
                    }
                    if (mateEnd) {
                        mateEnds++;
                    }
                    NodeAccounting acct = searcher.nodeAccounting(result);
                    // The searcher resets the table counters when a search starts, so these are the counts of this
                    // search alone and need no differencing.
                    TranspositionTable.ReplacementStats now = table.getReplacementStats();
                    System.out.println(mode + "\t" + hashMb + "\t" + ways + "\t" + seq + "\t" + pass + "\t" + i
                            + "\t" + depth + "\t" + result.nodesVisited() + "\t" + result.quiescenceNodes()
                            + "\t" + result.ttHits() + "\t" + counter(table.getProbes()) + "\t" + counter(table.getHits())
                            + "\t" + table.hashfull()
                            + "\t" + counter(now.storeCalls()) + "\t" + counter(now.emptyFills())
                            + "\t" + counter(now.sameKeyUpdates()) + "\t" + counter(now.sameKeyRefusals())
                            + "\t" + counter(now.staleEvictions()) + "\t" + counter(now.freshEvictions())
                            + "\t" + counter(now.freshDeeperEvictions())
                            + "\t" + (Board.NODE_ACCOUNTING ? acct.ttCuts() : -1) + "\t" + elapsed);
                    totalNodes += result.nodesVisited();
                    totalNanos += elapsed;
                }
            }
        }
        System.err.println("TOTAL nodes=" + totalNodes + " elapsed_ms=" + totalNanos / 1_000_000
                + " nps=" + (totalNanos > 0 ? totalNodes * 1_000_000_000L / totalNanos : 0)
                + " mate_ended_searches=" + mateEnds);
    }

    /** The engine's mate score and ply bound (Searcher.MATE_SCORE and MAX_PLY, which are package private). */
    private static final int MATE_SCORE = 100_000;
    private static final int MAX_PLY = 128;

    /** True in a counter run. A timing run leaves the table statistics off, as the production engine does. */
    private static boolean stats;

    /** A counter value, or -1 in a timing run, where nothing is counted and a zero would read as a measurement. */
    private static long counter(long value) {
        return stats ? value : -1;
    }

    private static TranspositionTable newTable(int hashMb) {
        TranspositionTable table = new TranspositionTable(hashMb);
        if (stats) {
            table.enableStats();
        }
        return table;
    }

    private static Searcher newSearcher(TranspositionTable table) {
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(table);
        searcher.setContempt(0);
        searcher.setInstrumentationEnabled(false);
        return searcher;
    }

    private static List<List<String>> readSequences(Path file) throws Exception {
        List<List<String>> sequences = new ArrayList<>();
        List<String> current = new ArrayList<>();
        for (String raw : Files.readAllLines(file)) {
            String line = raw.trim();
            if (line.isEmpty()) {
                if (!current.isEmpty()) {
                    sequences.add(current);
                    current = new ArrayList<>();
                }
            } else if (!line.startsWith("#")) {
                current.add(line);
            }
        }
        if (!current.isEmpty()) {
            sequences.add(current);
        }
        return sequences;
    }
}
