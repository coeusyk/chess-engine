import coeusyk.game.chess.core.models.*;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.*;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

/** Deeper probe of the failed assertion ply123ForcedKf6AdjudicatesRepetitionWithFullHistoryAndMatesFromFenOnly.
 *  Same position and settings, at several depth limits, from the test's warm table and from an empty one, with the move
 *  forced as in the test and with all moves allowed. Argument: the test source, for its move list; then the depths. */
public class MateTrace {
    public static void main(String[] a) throws Exception {
        String src = Files.readString(Path.of(a[0]));
        String list = src.substring(src.indexOf("GAME_2500_BLACK_MOVES = List.of("), src.indexOf(");", src.indexOf("GAME_2500_BLACK_MOVES")));
        List<String> moves = new ArrayList<>();
        Matcher m = Pattern.compile("\"([a-h][1-8][a-h][1-8])\"").matcher(list);
        while (m.find()) moves.add(m.group(1));
        Board b = new Board();
        for (int i = 0; i < 123; i++) b.makeMove(legal(b, moves.get(i)));
        String fen = b.toFen();
        System.out.println(fen);
        for (boolean forced : new boolean[]{true, false}) for (boolean warm : new boolean[]{true, false})
            for (int i = 1; i < a.length; i++) {
                TranspositionTable t = new TranspositionTable(64);
                if (warm) {
                    Board g = new Board();
                    for (int ply = 0; ply < 123; ply++) {
                        if (ply >= 93 && ply % 2 == 1) { t.incrementGeneration(); searcher(t).iterativeDeepening(g, 13); }
                        g.makeMove(legal(g, moves.get(ply)));
                    }
                    t.incrementGeneration();
                }
                Board root = new Board(fen);
                Searcher s = searcher(t);
                if (forced) s.setSearchMoves(List.of(legal(root, "g7f6")));
                SearchResult r = s.iterativeDeepening(root, Integer.parseInt(a[i]));
                System.out.printf("%-6s %-5s limit %2s: %s score %6d reached %2d nodes %d%n", forced ? "forced" : "free", warm ? "warm" : "cold",
                        a[i], uci(r.bestMove()), r.scoreCp(), r.depthReached(), r.nodesVisited());
            }
    }
    static Searcher searcher(TranspositionTable t) { Searcher s = new Searcher(); s.setSharedTranspositionTable(t); s.setContempt(50); return s; }
    static String uci(Move v) { return "" + (char) ('a' + v.startSquare % 8) + (8 - v.startSquare / 8) + (char) ('a' + v.targetSquare % 8) + (8 - v.targetSquare / 8); }
    static Move legal(Board b, String u) {
        return new MovesGenerator(b).getActiveMoves(b.getActiveColor()).stream().filter(v -> uci(v).equals(u)).findFirst().orElseThrow();
    }
}
