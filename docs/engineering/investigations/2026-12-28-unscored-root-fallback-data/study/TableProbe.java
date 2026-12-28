import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.QuietHistory;
import coeusyk.game.chess.core.search.SearchNodeBudget;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.function.BooleanSupplier;

/**
 * Says for each position of the study whether the table held a legal root move when the search that answers it began.
 * UCI does not report this, so the two searches of study.py are repeated here through the public API of a jar, with what
 * UciApplication does for them: a table of 16 MB, a generation step per search, one quiet history, a new Searcher per
 * search and a node budget. study.py compares the answers with those of the UCI engine and reports every difference.
 *
 * TableProbe POSITIONS EVALUATOR EARLIER_NODES NETWORK OUT
 */
public final class TableProbe {

    static NnueNetwork network;

    static String square(int s) {
        return "" + (char) ('a' + s % 8) + (8 - s / 8);
    }

    static String uci(Move m) {
        if (m == null) return "0000";
        String r = m.reaction == null || !m.reaction.startsWith("promote-") ? "" : m.reaction.substring(8);
        return square(m.startSquare) + square(m.targetSquare) + r;
    }

    static List<Move> legal(Board b) {
        return new MovesGenerator(b).getActiveMoves(b.getActiveColor());
    }

    static void play(Board b, String name) {
        for (Move m : legal(b)) {
            if (uci(m).equals(name)) {
                b.makeMove(m);
                return;
            }
        }
        throw new IllegalStateException(name + " is not legal in " + b.toFen());
    }

    static SearchResult search(Board board, TranspositionTable table, QuietHistory history, String evaluator, long nodes) {
        table.incrementGeneration();
        Searcher s = new Searcher();
        s.setSharedTranspositionTable(table);
        s.setQuietHistory(history);
        s.setPawnHashSizeMb(1);
        s.setContempt(0);
        if (evaluator.equals("nnue")) s.setEvaluatorStrategy(new NnueEvaluator(network, false));
        SearchNodeBudget budget = SearchNodeBudget.unshared(nodes);
        s.setNodeBudget(budget);
        BooleanSupplier stop = budget::isExhausted;
        return s.iterativeDeepening(board.snapshotForSearch().newBoard(), 127, stop, stop, null);
    }

    public static void main(String[] args) throws Exception {
        String evaluator = args[1];
        long earlierNodes = Long.parseLong(args[2]);
        network = NnueNetwork.load(Path.of(args[3]));
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        try (PrintWriter out = new PrintWriter(args[4])) {
            out.println("id\ttable_move\tanswer\tearlier_best\tearlier_depth");
            for (String line : lines.subList(1, lines.size())) {
                String[] f = line.split("\t", -1);
                String[] moves = f[2].split(" ");
                TranspositionTable table = new TranspositionTable(16);
                QuietHistory history = new QuietHistory();
                Board board = new Board(f[1]);
                for (int i = 0; i < moves.length - 2; i++) play(board, moves[i]);
                String earlierBest = "-";
                int earlierDepth = 0;
                // The engine answers a position with one legal move without a search.
                if (legal(board).size() > 1) {
                    SearchResult earlier = search(board, table, history, evaluator, earlierNodes);
                    earlierBest = uci(earlier.bestMove());
                    earlierDepth = earlier.depthReached();
                }
                play(board, moves[moves.length - 2]);
                play(board, moves[moves.length - 1]);
                long data = table.probeData(board.getZobristHash());
                boolean tableMove = false;
                if (data != TranspositionTable.MISS && TranspositionTable.bestMoveOf(data) != Move.NONE) {
                    int packed = TranspositionTable.bestMoveOf(data);
                    String name = uci(new Move(Move.from(packed), Move.to(packed), Move.reactionOf(packed)));
                    tableMove = legal(board).stream().anyMatch(m -> uci(m).equals(name));
                }
                SearchResult answer = search(board, table, history, evaluator, 1);
                if (answer.depthReached() != 0) throw new IllegalStateException("scored " + f[0]);
                out.println(f[0] + "\t" + (tableMove ? 1 : 0) + "\t" + uci(answer.bestMove()) + "\t" + earlierBest
                        + "\t" + earlierDepth);
            }
        }
    }
}
