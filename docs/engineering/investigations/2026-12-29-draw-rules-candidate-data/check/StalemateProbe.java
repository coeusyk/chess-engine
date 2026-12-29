package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.util.Random;
import java.util.TreeMap;

/**
 * Random stalemates of 3 to 14 pieces, each given to quiescence with many windows. The value of a stalemate is 0, so an
 * answer is wrong when it contradicts 0 as a fail-soft result of its window. Run once against each build's classes.
 * Arguments: positions wanted per piece count, seed.
 */
public class StalemateProbe {
    static final int[] OFFSETS = {-2000, -1500, -1100, -900, -600, -300, -100, -1, 0, 1, 100, 300, 600, 900, 1100, 1500, 2000, 3000};

    public static void main(String[] args) {
        int wanted = Integer.parseInt(args[0]);
        Random r = new Random(Long.parseLong(args[1]));
        Searcher searcher = new Searcher();
        searcher.setContempt(50);
        ClassicalEvaluator eval = new ClassicalEvaluator();
        // bucket -> {positions, statically ahead, windows, wrong, positions with a wrong window, wrong where static <= 0}
        TreeMap<Integer, long[]> stats = new TreeMap<>();
        String[] example = new String[32];
        String[] exampleAhead = new String[32];
        int[] found = new int[32];
        long tries = 0, compared = 0, disagreements = 0;
        long deadline = System.nanoTime() + 240L * 1_000_000_000L;
        while (System.nanoTime() < deadline) {
            tries++;
            String fen = random(r);
            if (fen == null) continue;
            Board board = new Board(fen);
            int pieces = Long.bitCount(board.getAllOccupancy());
            if (pieces > 14 || found[pieces] >= wanted) continue;
            int[] moves = new int[256];
            boolean none = MovesGenerator.generate(board, moves) == 0;
            compared++;
            if (none == MovesGenerator.hasLegalMove(board, moves)) disagreements++;
            if (board.isActiveColorInCheck() || !none) continue;
            // the other side must not be in check
            String[] parts = fen.split(" ");
            parts[1] = parts[1].equals("w") ? "b" : "w";
            if (new Board(String.join(" ", parts)).isActiveColorInCheck()) continue;
            found[pieces]++;
            long[] s = stats.computeIfAbsent(pieces, k -> new long[6]);
            int v = eval.evaluate(board);
            s[0]++;
            if (v > 0) s[1]++;
            boolean any = false;
            for (int offset : OFFSETS) {
                for (int width : new int[]{1, 200}) {
                    int beta = v + offset + (width == 1 ? 0 : width);
                    int alpha = beta - width;
                    int got = searcher.quiescenceForTesting(new Board(fen), alpha, beta, 0);
                    s[2]++;
                    boolean wrong = got >= beta ? got > 0 : got <= alpha ? got < 0 : got != 0;
                    if (wrong) {
                        s[3]++;
                        any = true;
                        if (v <= 0) s[5]++;
                        if (example[pieces] == null && v < 0) example[pieces] = fen + " | static " + v + " window (" + alpha + "," + beta + ") got " + got;
                        if (exampleAhead[pieces] == null && v > 0) exampleAhead[pieces] = fen + " | static " + v + " window (" + alpha + "," + beta + ") got " + got;
                    }
                }
            }
            if (any) s[4]++;
        }
        System.out.println("tries " + tries + "; hasLegalMove against generate: " + compared + " positions, "
                + disagreements + " disagreements");
        System.out.println("pieces positions staticallyAhead windows wrongWindows positionsWithAWrongWindow wrongWhereStaticNotAhead");
        for (var e : stats.entrySet()) {
            long[] s = e.getValue();
            System.out.println(e.getKey() + " " + s[0] + " " + s[1] + " " + s[2] + " " + s[3] + " " + s[4] + " " + s[5]);
        }
        for (int p = 3; p < 15; p++) {
            if (example[p] != null) System.out.println("behind " + p + ": " + example[p]);
            if (exampleAhead[p] != null) System.out.println("ahead " + p + ": " + exampleAhead[p]);
        }
    }

    /** A king in or near a corner, blocked pawn pairs and a few other men, kings apart. Null when the draw fails. */
    static String random(Random r) {
        char[] b = new char[64]; // index 0 is a8
        boolean blackToMove = true;
        int[] corners = {0, 1, 7, 8, 15, 56, 63, 57, 48, 62, 2, 5};
        int bk = r.nextInt(3) == 0 ? r.nextInt(64) : corners[r.nextInt(corners.length)];
        int wk = r.nextInt(64);
        if (Math.abs(bk % 8 - wk % 8) <= 1 && Math.abs(bk / 8 - wk / 8) <= 1) return null;
        b[bk] = 'k';
        b[wk] = 'K';
        int pairs = r.nextInt(6);
        for (int i = 0; i < pairs; i++) {
            int s = 8 + r.nextInt(40); // black pawn on rank 7..3, white pawn under it
            if (b[s] != 0 || b[s + 8] != 0) continue;
            b[s] = 'p';
            b[s + 8] = 'P';
        }
        String attackers = "QRBNP";
        int white = r.nextInt(6);
        for (int i = 0; i < white; i++) {
            char c = attackers.charAt(r.nextInt(5));
            int s = r.nextInt(64);
            if (b[s] != 0 || (c == 'P' && (s < 8 || s >= 56))) continue;
            b[s] = c;
        }
        String men = "qrbnp";
        int black = r.nextInt(3) == 0 ? r.nextInt(6) : 0;
        for (int i = 0; i < black; i++) {
            char c = men.charAt(r.nextInt(5));
            int s = r.nextInt(64);
            if (b[s] != 0 || (c == 'p' && (s < 8 || s >= 56))) continue;
            b[s] = c;
        }
        StringBuilder fen = new StringBuilder();
        for (int rank = 0; rank < 8; rank++) {
            int gap = 0;
            for (int file = 0; file < 8; file++) {
                char p = b[rank * 8 + file];
                if (p == 0) { gap++; continue; }
                if (gap > 0) { fen.append(gap); gap = 0; }
                fen.append(p);
            }
            if (gap > 0) fen.append(gap);
            if (rank < 7) fen.append('/');
        }
        return fen.append(blackToMove ? " b - - 0 1" : " w - - 0 1").toString();
    }
}
