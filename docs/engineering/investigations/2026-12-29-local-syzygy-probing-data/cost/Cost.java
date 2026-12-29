import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.search.NodeAccounting;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;
import coeusyk.game.chess.core.syzygy.WDLResult;

import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** Diagnostic only: probe counts, bytes allocated per search and process memory. Usage: Cost TABLES DEPTH */
public class Cost {

    static final String[][] POSITIONS = {
            {"6 men rook", "8/8/4k3/4p3/8/4K3/4P3/4R2r w - - 0 1"},
            {"6 men pawns", "8/5k2/5p2/6p1/6P1/5P2/5K2/8 w - - 0 1"},
            {"7 men knight", "8/5pk1/6p1/8/8/5PP1/5K2/3N4 w - - 0 1"},
            {"8 men bishops", "8/6k1/5p1p/8/8/5P1P/1b3BK1/8 w - - 0 1"},
            {"9 men bishop", "8/pp3k2/2p5/8/8/2P5/PP3K2/3B4 w - - 0 1"},
            {"10 men rook", "8/5pkp/6p1/8/8/5PP1/r4K1P/3R4 w - - 0 1"},
    };

    static final class Counting implements SyzygyProber {
        final SyzygyProber delegate;
        long calls;
        Counting(SyzygyProber delegate) { this.delegate = delegate; }
        @Override public WDLResult probeWDL(Board board) { calls++; return delegate.probeWDL(board); }
        @Override public DTZResult probeDTZ(Board board) { return delegate.probeDTZ(board); }
        @Override public boolean isAvailable() { return delegate.isAvailable(); }
        @Override public int getPieceLimit() { return delegate.getPieceLimit(); }
        @Override public RootRanking rankRootMoves(Board board, List<Move> moves) {
            return delegate.rankRootMoves(board, moves);
        }
    }

    static String memory() throws Exception {
        StringBuilder out = new StringBuilder();
        for (String line : Files.readAllLines(Path.of("/proc/self/status"))) {
            if (line.startsWith("VmRSS") || line.startsWith("VmSize") || line.startsWith("RssFile")
                    || line.startsWith("RssAnon")) {
                out.append(line.replaceAll("\\s+", " ")).append("; ");
            }
        }
        long mapped = 0;
        int files = 0;
        String previous = "";
        for (String line : Files.readAllLines(Path.of("/proc/self/maps"))) {
            if (!line.contains(".rtb")) continue;
            String[] parts = line.split("\\s+");
            String[] range = parts[0].split("-");
            mapped += Long.parseUnsignedLong(range[1], 16) - Long.parseUnsignedLong(range[0], 16);
            if (!parts[parts.length - 1].equals(previous)) files++;
            previous = parts[parts.length - 1];
        }
        return out + "tables mapped: " + files + " files, " + mapped / 1024 / 1024 + " MiB";
    }

    public static void main(String[] args) throws Exception {
        int depth = Integer.parseInt(args[1]);
        com.sun.management.ThreadMXBean threads =
                (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        System.gc();
        System.out.println("before opening: " + memory());
        SyzygyTables tables = SyzygyTables.open(args[0]);
        System.gc();
        System.out.println("opened " + tables.wdlFiles() + " WDL, " + tables.dtzFiles() + " DTZ, up to "
                + tables.maxPieces() + " men: " + memory());
        // The first round maps the tables a search reaches and compiles the code; only the second is measured.
        for (int round = 0; round < 2; round++) {
            for (String[] position : POSITIONS) {
                long[] bytes = new long[2];
                long[] nodes = new long[2];
                long probes = 0;
                long returns = 0;
                long entries = 0;
                for (int probing = 0; probing < 2; probing++) {
                    Searcher searcher = new Searcher();
                    Counting prober = new Counting(new LocalSyzygyProber(tables, true));
                    if (probing == 1) searcher.setSyzygyProber(prober);
                    Board board = new Board(position[1]).snapshotForSearch().newBoard(); // as UCI searches it
                    long id = Thread.currentThread().threadId();
                    long before = threads.getThreadAllocatedBytes(id);
                    SearchResult result = searcher.searchDepth(board, depth);
                    bytes[probing] = threads.getThreadAllocatedBytes(id) - before;
                    nodes[probing] = result.nodesVisited();
                    if (probing == 1) {
                        probes = prober.calls;
                        NodeAccounting a = searcher.nodeAccounting(result);
                        returns = a.syzygyReturns();
                        entries = a.abEntries();
                        if (a.entryResidual() != 0 || a.callResidual() != 0 || a.quiescenceResidual() != 0) {
                            throw new IllegalStateException("accounting identity broken: " + position[1]);
                        }
                    }
                }
                if (round == 1) {
                    System.out.printf("%s | depth %d | off: %d nodes, %d bytes | on: %d nodes, %d bytes, %d probes,"
                                    + " %d returns, %d alpha-beta entries | %.1f probes per 1000 entries%n",
                            position[0], depth, nodes[0], bytes[0], nodes[1], bytes[1], probes, returns, entries,
                            entries == 0 ? 0 : 1000.0 * probes / entries);
                }
            }
        }
        System.out.println("after the searches: " + memory());
    }
}
