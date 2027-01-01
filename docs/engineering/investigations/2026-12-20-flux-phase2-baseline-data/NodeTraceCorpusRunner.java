import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * Computes level-2 ordered node-trace hashes over a corpus (31 bench positions plus EPD suites).
 * Must be run with -Dvex.traceHash=true.
 * Usage: NodeTraceCorpusRunner bench31.txt epdDir depth hashMb classical|nnue
 */
public class NodeTraceCorpusRunner {
    private static final String[] EPD_FILES = {
            "opening.epd", "middlegame.epd", "tactical.epd", "endgame.epd", "quiet.epd"
    };

    public static void main(String[] args) throws Exception {
        if (!Searcher.TRACE_HASH) {
            throw new IllegalStateException("Run with -Dvex.traceHash=true");
        }
        if (args.length < 5) {
            System.err.println("Usage: NodeTraceCorpusRunner bench31.txt epdDir depth hashMb classical|nnue");
            System.exit(2);
        }
        Path benchFile = Path.of(args[0]);
        Path epdDir = Path.of(args[1]);
        int depth = Integer.parseInt(args[2]);
        int hashMb = Integer.parseInt(args[3]);
        String evalMode = args[4].toLowerCase(java.util.Locale.ROOT);

        List<String> fens = new ArrayList<>();
        for (String line : Files.readAllLines(benchFile)) {
            String trimmed = line.trim();
            if (!trimmed.isEmpty() && !trimmed.startsWith("#")) {
                fens.add(trimmed);
            }
        }
        for (String name : EPD_FILES) {
            for (String line : Files.readAllLines(epdDir.resolve(name))) {
                String trimmed = line.trim();
                if (trimmed.isEmpty() || trimmed.startsWith("#")) continue;
                String[] parts = trimmed.split("\\s+");
                if (parts.length >= 4) {
                    fens.add(parts[0] + " " + parts[1] + " " + parts[2] + " " + parts[3] + " 0 1");
                }
            }
        }

        NnueNetwork network = null;
        if (evalMode.equals("nnue")) {
            try (InputStream in = NodeTraceCorpusRunner.class.getResourceAsStream("/nnue/empyrean-1.nnue")) {
                if (in == null) {
                    throw new IllegalStateException("Bundled resource /nnue/empyrean-1.nnue missing from jar");
                }
                network = NnueNetwork.load(in);
            }
        } else if (!evalMode.equals("classical")) {
            throw new IllegalArgumentException("evalMode must be classical or nnue");
        }

        long combinedHash = 0xCBF29CE484222325L;
        long totalMakes = 0;
        long totalNodes = 0;
        System.out.println("index\tdepth\tnodes\ttrace_count\ttrace_hash");
        for (int i = 0; i < fens.size(); i++) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(hashMb);
            searcher.setContempt(0);
            searcher.setInstrumentationEnabled(false);
            if (network != null) {
                searcher.setEvaluatorStrategy(new NnueEvaluator(network));
            }
            Board board = new Board(fens.get(i));
            board.setSearchMode(true);
            SearchResult res = searcher.searchDepth(board, depth);
            if (res.aborted()) {
                throw new AssertionError("Aborted search at index " + i);
            }
            long h = searcher.nodeTraceHash();
            long c = searcher.nodeTraceCount();
            combinedHash = (combinedHash ^ h ^ ((long) i << 32) ^ res.depthReached()) * 0x100000001B3L;
            totalMakes += c;
            totalNodes += res.nodesVisited();
            System.out.printf("%d\t%d\t%d\t%d\t%016x%n", i, res.depthReached(), res.nodesVisited(), c, h);
        }
        System.err.printf("TRACE_TOTAL eval=%s depth=%d hash_mb=%d positions=%d nodes=%d makes=%d combined_hash=%016x%n",
                evalMode, depth, hashMb, fens.size(), totalNodes, totalMakes, combinedHash);
    }
}
