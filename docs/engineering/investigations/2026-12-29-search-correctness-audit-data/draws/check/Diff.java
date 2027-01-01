import coeusyk.game.chess.core.models.*;
import coeusyk.game.chess.core.search.*;
import java.io.*;

/** For each FEN on stdin, searches depths 1..D with a fresh Searcher per depth; prints "move:score" per depth. */
public class Diff {
    static String sq(int s) { return "" + (char) ('a' + s % 8) + (8 - s / 8); }
    public static void main(String[] args) throws Exception {
        int maxD = Integer.parseInt(args[0]);
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        String fen;
        while ((fen = in.readLine()) != null) {
            StringBuilder sb = new StringBuilder(fen);
            Searcher s = new Searcher();
            s.setTranspositionTableSizeMb(1);
            for (int d = 1; d <= maxD; d++) {
                SearchResult r = s.searchDepth(new Board(fen), d);
                Move m = r.bestMove();
                sb.append(';').append(m == null ? "none" : sq(m.startSquare) + sq(m.targetSquare)).append(':').append(r.scoreCp());
            }
            System.out.println(sb);
        }
    }
}
