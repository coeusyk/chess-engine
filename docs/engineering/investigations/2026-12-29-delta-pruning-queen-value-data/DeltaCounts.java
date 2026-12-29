package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * Counts for the queen value of the quiescence delta pruning. measure.py compiles it against an engine jar and runs it
 * against the same jar. The evaluator argument is "classical" or the path of a network file.
 *
 * <pre>
 *   bench    fens depth evaluator   nodes, qnodes and moves made of each position (needs -Dvex.nodeAccounting=true)
 *   children parents count          queen captures of the parent positions, as the positions after the capture
 *   scan     children evaluator     how many of them fail low on a window 100 below their value
 *   moves    fens depth evaluator   root move and score of each position (-Dvex.off=q_delta turns delta pruning off)
 * </pre>
 */
public final class DeltaCounts {
    private static final int INF = 100_000;
    private static NnueNetwork network;

    public static void main(String[] args) throws Exception {
        switch (args[0]) {
            case "bench" -> bench(lines(args[1]), Integer.parseInt(args[2]), args[3]);
            case "children" -> children(lines(args[1]), Integer.parseInt(args[2]));
            case "scan" -> scan(lines(args[1]), args[2]);
            case "moves" -> moves(lines(args[1]), Integer.parseInt(args[2]), args[3]);
            default -> throw new IllegalArgumentException(args[0]);
        }
    }

    private static List<String> lines(String path) throws Exception {
        return Files.readAllLines(Path.of(path));
    }

    private static EvaluatorStrategy evaluator(String name) throws Exception {
        if (name.equals("classical")) {
            return new ClassicalEvaluator();
        }
        if (network == null) {
            network = NnueNetwork.load(Path.of(name));
        }
        return new NnueEvaluator(network);
    }

    private static Searcher searcher(SearchSwitches switches, EvaluatorStrategy evaluator) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setEvaluatorStrategy(evaluator);
        return searcher;
    }

    private static SearchResult search(String fen, int depth, int hashMb, String evaluator, Searcher[] out)
            throws Exception {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(hashMb);
        searcher.setEvaluatorStrategy(evaluator(evaluator));
        Board board = new Board(fen);
        board.setSearchMode(true);
        out[0] = searcher;
        return searcher.searchDepth(board, depth);
    }

    /** The bench protocol: a new searcher and a 16 MB table for each position. */
    private static void bench(List<String> fens, int depth, String evaluator) throws Exception {
        long[] total = new long[4];
        System.out.println("index\tnodes\tqnodes\tq_makes\tsearch_makes\tmove\tscore");
        Searcher[] used = new Searcher[1];
        for (int i = 0; i < fens.size(); i++) {
            SearchResult r = search(fens.get(i), depth, 16, evaluator, used);
            NodeAccounting a = used[0].nodeAccounting(r);
            long[] row = {a.nodesVisited(), a.quiescenceNodes(), a.qMakes(), a.allSearchMakes()};
            for (int k = 0; k < total.length; k++) {
                total[k] += row[k];
            }
            System.out.println((i + 1) + "\t" + row[0] + "\t" + row[1] + "\t" + row[2] + "\t" + row[3] + "\t"
                    + uci(r.bestMove()) + "\t" + r.scoreCp());
        }
        System.out.println("total\t" + total[0] + "\t" + total[1] + "\t" + total[2] + "\t" + total[3] + "\t-\t-");
    }

    private static void children(List<String> parents, int count) throws Exception {
        EvaluatorStrategy eval = evaluator("classical");
        Searcher production = searcher(SearchSwitches.production(), eval);
        int done = 0;
        for (String fen : parents) {
            Board root = new Board(fen);
            int[] moves = new int[256];
            int n = MovesGenerator.generate(root, moves);
            for (int i = 0; i < n && done < count; i++) {
                Board child = new Board(fen);
                long theirQueens = child.getActiveColor() == Piece.White ? child.getBlackQueens() : child.getWhiteQueens();
                if ((theirQueens & (1L << Move.to(moves[i]))) == 0) {
                    continue;
                }
                child.makeMove(moves[i]);
                String childFen = child.toFen();
                Board board = new Board(childFen);
                eval.reset(board);
                if (Math.abs(production.quiescenceForTesting(board, -INF, INF, 0)) > 5000) {
                    continue;
                }
                System.out.println(childFen);
                done++;
            }
            if (done == count) {
                return;
            }
        }
        throw new IllegalStateException("only " + done + " children from " + parents.size() + " parents");
    }

    /**
     * The reference is the value with delta pruning off on a full window, which is the same for every build. The window
     * 100 below it must fail high.
     */
    private static void scan(List<String> children, String evaluator) throws Exception {
        EvaluatorStrategy offEval = evaluator(evaluator);
        Searcher off = searcher(SearchSwitches.withOff(SearchSwitches.Feature.Q_DELTA), offEval);
        EvaluatorStrategy onEval = evaluator(evaluator);
        Searcher on = searcher(SearchSwitches.production(), onEval);
        System.out.println("fen\treference\treturned\tfail_low");
        for (String fen : children) {
            Board a = new Board(fen);
            offEval.reset(a);
            int reference = off.quiescenceForTesting(a, -INF, INF, 0);
            Board b = new Board(fen);
            onEval.reset(b);
            int alpha = reference - 100;
            int returned = on.quiescenceForTesting(b, alpha, alpha + 1, 0);
            System.out.println(fen + "\t" + reference + "\t" + returned + "\t" + (returned <= alpha ? 1 : 0));
        }
    }

    private static void moves(List<String> fens, int depth, String evaluator) throws Exception {
        System.out.println("fen\tmove\tscore\tnodes\tqnodes");
        Searcher[] used = new Searcher[1];
        for (String fen : fens) {
            SearchResult r = search(fen, depth, 64, evaluator, used);
            System.out.println(fen + "\t" + uci(r.bestMove()) + "\t" + r.scoreCp() + "\t" + r.nodesVisited() + "\t"
                    + r.quiescenceNodes());
        }
    }

    private static String uci(Move move) {
        String text = square(move.startSquare) + square(move.targetSquare);
        boolean promotion = move.reaction != null && move.reaction.startsWith("promote-");
        return promotion ? text + move.reaction.substring(8, 9) : text;
    }

    private static String square(int index) {
        return "" + (char) ('a' + index % 8) + (char) ('8' - index / 8);
    }
}
