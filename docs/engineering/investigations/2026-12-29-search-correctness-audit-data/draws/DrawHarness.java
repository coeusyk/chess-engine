import coeusyk.game.chess.core.models.*;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import java.io.*;
import java.util.*;

/** Line protocol over Board's draw predicates. NEW fen | M uci | SNAP | NULL | UNNULL | UNDO | Q */
public class DrawHarness {
    static String uci(int m) {
        int f = Move.from(m), t = Move.to(m);
        String s = "" + (char) ('a' + f % 8) + (8 - f / 8) + (char) ('a' + t % 8) + (8 - t / 8);
        int flag = Move.flag(m);
        if (flag == Move.FLAG_PROMO_Q) s += "q";
        if (flag == Move.FLAG_PROMO_R) s += "r";
        if (flag == Move.FLAG_PROMO_B) s += "b";
        if (flag == Move.FLAG_PROMO_N) s += "n";
        return s;
    }

    public static void main(String[] args) throws Exception {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        Board board = null;
        Deque<Board.NullMoveState> nulls = new ArrayDeque<>();
        int[] moves = new int[256];
        String line;
        StringBuilder out = new StringBuilder();
        while ((line = in.readLine()) != null) {
            if (line.startsWith("NEW ")) { board = new Board(line.substring(4)); nulls.clear(); }
            else if (line.startsWith("M ")) {
                String want = line.substring(2);
                int n = MovesGenerator.generate(board, moves);
                int found = -1;
                for (int i = 0; i < n; i++) if (uci(moves[i]).equals(want)) found = moves[i];
                if (found == -1) { out.append("ILLEGAL ").append(want).append(' ').append(board.toFen()).append('\n'); }
                else board.makeMove(found);
            }
            else if (line.equals("SNAP")) { board = board.snapshotForSearch().newBoard(); nulls.clear(); }
            else if (line.equals("NULL")) nulls.push(board.makeNullMove());
            else if (line.equals("UNNULL")) board.unmakeNullMove(nulls.pop());
            else if (line.equals("UNDO")) board.unmakeMove();
            else if (line.equals("Q")) {
                int n = MovesGenerator.generate(board, moves);
                StringBuilder lm = new StringBuilder();
                for (int i = 0; i < n; i++) lm.append(uci(moves[i])).append(',');
                Board re = new Board(board.toFen());
                out.append(board.getZobristHash()).append(';').append(board.toFen()).append(';')
                   .append(board.isRepetitionDraw() ? 1 : 0).append(';')
                   .append(board.isThreefoldRepetition() ? 1 : 0).append(';')
                   .append(board.reversibleOccurrenceCount()).append(';')
                   .append(board.isFiftyMoveRuleDraw() ? 1 : 0).append(';')
                   .append(board.isInsufficientMaterial() ? 1 : 0).append(';')
                   .append(board.isCheckmate() ? 1 : 0).append(';')
                   .append(board.isStalemate() ? 1 : 0).append(';')
                   .append(re.getZobristHash() == board.getZobristHash() ? 1 : 0).append(';')
                   .append(board.getHalfmoveClock()).append(';')
                   .append(lm).append('\n');
            }
        }
        System.out.print(out);
    }
}
