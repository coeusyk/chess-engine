package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.util.Random;

/**
 * Quiescence below the entry node at clock 100: mate keeps its score, stalemate is 0, anything else is the draw with
 * contempt. Positions are random, the reference is move generation and the check flag. Arguments: positions, seed.
 */
public class Clock100Probe {
    public static void main(String[] args) {
        int wanted = Integer.parseInt(args[0]);
        Random r = new Random(Long.parseLong(args[1]));
        Searcher searcher = new Searcher();
        searcher.setContempt(50);
        int[] moves = new int[256];
        long[] seen = new long[3];   // mate, stalemate, other
        long[] wrong = new long[3];
        String example = null;
        long done = 0;
        while (done < wanted || (seen[0] < 200 && done < 40L * wanted)) {
            String fen = StalemateProbe.random(r);
            if (fen == null) continue;
            fen = fen.replace(" - - 0 1", " - - 100 80");
            if (r.nextBoolean()) {
                // give the side to move a check: an attacker piece anywhere
                int space = fen.indexOf(' ');
                fen = fen.substring(0, space).replaceFirst("1", "Q") + fen.substring(space);
            }
            Board board;
            try {
                board = new Board(fen);
            } catch (RuntimeException malformed) {
                continue;
            }
            String[] parts = fen.split(" ");
            parts[1] = "w";
            if (new Board(String.join(" ", parts)).isActiveColorInCheck()) continue;
            done++;
            boolean none = MovesGenerator.generate(board, moves) == 0;
            boolean check = board.isActiveColorInCheck();
            int kind = none ? (check ? 0 : 1) : 2;
            seen[kind]++;
            int got = searcher.quiescenceForTesting(new Board(fen), -Searcher.MATE_SCORE, Searcher.MATE_SCORE, 1);
            boolean ok = kind == 0 ? got == -Searcher.MATE_SCORE : kind == 1 ? got == 0 : got == 0 || Math.abs(got) == 50;
            if (!ok) {
                wrong[kind]++;
                if (example == null) example = fen + " got " + got + " kind " + kind;
            }
        }
        System.out.println("positions " + done);
        System.out.println("checkmates " + seen[0] + " wrong " + wrong[0] + "; stalemates " + seen[1] + " wrong " + wrong[1]
                + "; other " + seen[2] + " wrong " + wrong[2]);
        System.out.println("first wrong: " + example);
    }
}
