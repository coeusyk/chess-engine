import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;

/**
 * Per-position identity vector runner for both Classical and bundled Empyrean I (NNUE) evaluators.
 * Usage: ReferenceVectorRunner corpus.txt depth hashMb classical|nnue
 * Output (stdout, TSV): index depth move score nodes qnodes tt_hits pv
 * (Elapsed time is omitted so identity files are deterministic and diff-clean.)
 */
public class ReferenceVectorRunner {
    public static void main(String[] args) throws Exception {
        if (args.length < 4) {
            System.err.println("Usage: ReferenceVectorRunner corpus.txt depth hashMb classical|nnue");
            System.exit(2);
        }
        List<String> fens = Files.readAllLines(Path.of(args[0])).stream()
                .map(String::trim).filter(s -> !s.isEmpty() && !s.startsWith("#")).collect(Collectors.toList());
        int depth = Integer.parseInt(args[1]);
        int hashMb = Integer.parseInt(args[2]);
        String evalMode = args[3].toLowerCase(java.util.Locale.ROOT);
        if (!evalMode.equals("classical") && !evalMode.equals("nnue")) {
            throw new IllegalArgumentException("evalMode must be classical or nnue, got: " + evalMode);
        }

        NnueNetwork network = null;
        if (evalMode.equals("nnue")) {
            try (InputStream in = ReferenceVectorRunner.class.getResourceAsStream("/nnue/empyrean-1.nnue")) {
                if (in == null) {
                    throw new IllegalStateException("Bundled resource /nnue/empyrean-1.nnue missing from jar");
                }
                network = NnueNetwork.load(in);
            }
        }

        System.out.println("index\tdepth\tmove\tscore\tnodes\tqnodes\ttt_hits\tpv");
        long totalNodes = 0;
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
            SearchResult result = searcher.searchDepth(board, depth);
            if (result.aborted() || result.depthReached() != depth) {
                throw new AssertionError("Incomplete search at index " + i);
            }
            assertLegal(board, result.principalVariation(), i);
            totalNodes += result.nodesVisited();
            System.out.println(i + "\t" + depth + "\t" + uci(result.bestMove()) + "\t" + result.scoreCp()
                    + "\t" + result.nodesVisited() + "\t" + result.quiescenceNodes() + "\t" + result.ttHits()
                    + "\t" + result.principalVariation().stream().map(ReferenceVectorRunner::uci).collect(Collectors.joining(" ")));
        }
        System.err.println("TOTAL eval=" + evalMode + " depth=" + depth + " hash_mb=" + hashMb
                + " positions=" + fens.size() + " nodes=" + totalNodes);
    }

    private static void assertLegal(Board board, List<Move> pv, int index) {
        for (Move move : pv) {
            boolean legal = new MovesGenerator(board).getAllMoves().stream().anyMatch(m -> m.pack() == move.pack());
            if (!legal) {
                throw new AssertionError("Illegal PV move at index " + index);
            }
            board.makeMove(move);
        }
    }

    private static String uci(Move move) {
        String suffix = move.reaction != null && move.reaction.startsWith("promote-") ? move.reaction.substring(8) : "";
        return "" + (char) ('a' + move.startSquare % 8) + (8 - move.startSquare / 8)
                + (char) ('a' + move.targetSquare % 8) + (8 - move.targetSquare / 8) + suffix;
    }
}
