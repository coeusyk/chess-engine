package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * The ply 109 and ply 123 searches of MateTtRepetitionRegressionTest, printed at growing depth limits instead of
 * asserted: whether a mate the test misses is found later or not at all. Argument: the game's moves, one per line.
 */
public class LabPly {
    private static List<String> moves;

    public static void main(String[] args) throws Exception {
        moves = Files.readAllLines(Path.of(args[0]));
        for (int depth : new int[]{13, 16}) {
            TranspositionTable warm = warmTable(93, 109);
            warm.incrementGeneration();
            report("warm", depth, replay(109), configured(warm).iterativeDeepening(replay(109), depth));
            warm.incrementGeneration();
            report("repeat", depth, replay(109), configured(warm).iterativeDeepening(replay(109), depth));
        }
        for (int depth = 13; depth <= 18; depth++) {
            SearchResult r = configured(new TranspositionTable(64)).iterativeDeepening(replay(109), depth);
            report("cold", depth, replay(109), r);
            if (r.scoreCp() > 99_000) break;
        }
        for (int depth = 14; depth <= 18; depth++) {
            TranspositionTable table = warmTable(93, 123);
            Board root = new Board(replay(123).toFen());
            Searcher searcher = new Searcher();
            searcher.setSharedTranspositionTable(table);
            searcher.setContempt(50);
            searcher.setSearchMoves(List.of(legal(root, "g7f6")));
            table.incrementGeneration();
            SearchResult r = searcher.iterativeDeepening(new Board(root.toFen()), depth);
            report("ply123-fen", depth, root, r);
            if (r.scoreCp() > 99_000) break;
        }
    }

    private static Searcher configured(TranspositionTable table) {
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(table);
        searcher.setContempt(50);
        return searcher;
    }

    private static TranspositionTable warmTable(int fromPly, int toPlyExclusive) {
        TranspositionTable table = new TranspositionTable(64);
        Board board = new Board();
        for (int ply = 0; ply < toPlyExclusive; ply++) {
            if (ply >= fromPly && ply % 2 == 1) {
                table.incrementGeneration();
                configured(table).iterativeDeepening(board, 13);
            }
            board.makeMove(legal(board, moves.get(ply)));
        }
        return table;
    }

    private static Board replay(int ply) {
        Board board = new Board();
        for (int i = 0; i < ply; i++) board.makeMove(legal(board, moves.get(i)));
        return board;
    }

    private static Move legal(Board board, String uci) {
        return new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                .filter(m -> uci(m).equals(uci.substring(0, 4))).findFirst().orElseThrow();
    }

    private static String uci(Move m) {
        return "" + (char) ('a' + m.startSquare % 8) + (char) ('8' - m.startSquare / 8)
                + (char) ('a' + m.targetSquare % 8) + (char) ('8' - m.targetSquare / 8);
    }

    private static void report(String what, int depth, Board root, SearchResult r) {
        Board board = new Board(root.toFen());
        for (Move m : r.principalVariation()) board.makeMove(legal(board, uci(m)));
        System.out.println("PLY " + what + " limit " + depth + " reached " + r.depthReached() + " score " + r.scoreCp()
                + " move " + uci(r.bestMove()) + " pv " + r.principalVariation().size()
                + " mates " + board.isCheckmate() + " nodes " + r.nodesVisited());
    }
}
