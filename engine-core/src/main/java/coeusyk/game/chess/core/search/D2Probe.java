package coeusyk.game.chess.core.search;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.io.Writer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;

/**
 * Lab instrument, never merged. Records what is known about a late quiet move before it is searched and what the search
 * of it gave, and counts where the nodes that generate moves cut off. It reads the board and evaluates, and writes only
 * its own state, so the tree is the same with it on. One thread. Off unless -Dvex.d2.out names a file.
 */
final class D2Probe {
    // Not a -Dvex property: the engine refuses the ones it does not know.
    static final boolean ON = System.getProperty("d2.out") != null;
    private static final int SAMPLE = Integer.getInteger("d2.sample", 61);
    private static final int KEYS = 12 * 64;

    static final int[] line = new int[256];
    private static final int[] lastPv = new int[256];
    private static final short[] cont = new short[KEYS * KEYS];
    private static long rootKey;
    private static long counter;
    private static Writer out;

    // Nodes that generated moves: [has a legal table move][outcome].
    private static final long[][] outcome = new long[2][7];
    private static final long[] generated = new long[1];
    private static final long[] searched = new long[1];
    static final int NO_CUT = 0, TT = 1, GOOD_CAPTURE = 2, KILLER = 3, QUIET = 4, LOSING_CAPTURE = 5, OTHER = 6;

    static {
        if (ON) {
            try {
                out = Files.newBufferedWriter(Path.of(System.getProperty("d2.out")));
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
            Runtime.getRuntime().addShutdownHook(new Thread(D2Probe::close));
        }
    }

    static void newRoot(Board board) {
        rootKey = board.getZobristHash();
        Arrays.fill(cont, (short) 0);
        Arrays.fill(line, -1);
    }

    static int key(Board board, int from, int to) {
        int piece = board.getPiece(from);
        int colour = Piece.isWhite(piece) ? 0 : 6;
        return (colour + Piece.type(piece) - 1) * 64 + to;
    }

    static void enter(int ply, boolean pv) {
        lastPv[ply] = pv || ply == 0 ? ply : lastPv[ply - 1];
    }

    /** 0 PV, 1 expected cut, 2 expected all, by the parity of the plies below the last PV node. */
    private static int nodeType(int ply, boolean pv) {
        if (pv) return 0;
        return ((ply - lastPv[ply]) & 1) == 1 ? 1 : 2;
    }

    private static boolean pawnAttacks(long pawns, boolean white, int sq) {
        int file = sq & 7;
        int a = white ? sq + 7 : sq - 7;
        int b = white ? sq + 9 : sq - 9;
        boolean hit = false;
        if ((white ? file > 0 : file < 7) && a >= 0 && a < 64) hit = (pawns & (1L << a)) != 0;
        if ((white ? file < 7 : file > 0) && b >= 0 && b < 64) hit |= (pawns & (1L << b)) != 0;
        return hit;
    }

    static boolean sample() {
        return counter++ % SAMPLE == 0;
    }

    /** The part of a record that is known before the move is made. */
    static String before(Board board, int move, int ply, boolean pv, int depth, int moveIndex, int quietsSeen,
                         boolean improving, int[][] history, int staticEval, int staticEvalRaw, int alpha, int ttMove) {
        int from = Move.from(move);
        int to = Move.to(move);
        int piece = board.getPiece(from);
        int k = key(board, from, to);
        int h = history[QuietHistory.row(piece)][to];
        int c1 = ply >= 1 && line[ply - 1] >= 0 ? cont[line[ply - 1] * KEYS + k] : 0;
        int c2 = ply >= 2 && line[ply - 2] >= 0 ? cont[line[ply - 2] * KEYS + k] : 0;
        boolean white = Piece.isWhite(piece);
        long enemyPawns = white ? board.getBlackPawns() : board.getWhitePawns();
        int ttCapture = ttMove != Move.NONE && (Move.isEnPassant(ttMove) || board.getPiece(Move.to(ttMove)) != Piece.None) ? 1 : 0;
        return rootKey + "," + depth + "," + moveIndex + "," + quietsSeen + "," + (improving ? 1 : 0) + "," + h + ","
                + c1 + "," + c2 + "," + (staticEval - alpha) + "," + nodeType(ply, pv) + ","
                + (ttMove != Move.NONE ? 1 : 0) + "," + ttCapture + "," + (staticEval - staticEvalRaw) + ","
                + Piece.type(piece) + "," + (pawnAttacks(enemyPawns, !white, to) ? 1 : 0) + ","
                + (pawnAttacks(enemyPawns, !white, from) ? 1 : 0);
    }

    static void record(String before, int hangs, int childValue, boolean reducedFailHigh, boolean raised, boolean cut) {
        try {
            out.write(before + "," + hangs + "," + childValue + "," + (reducedFailHigh ? 1 : 0) + ","
                    + (raised ? 1 : 0) + "," + (cut ? 1 : 0) + "\n");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static void quietCutoff(Board board, int move, int[] quiets, int quietCount, int ply, int depth) {
        int bonus = Math.max(0, Math.min(170 * depth - 87, 1_500));
        update(board, move, ply, bonus);
        for (int q = 0; q < quietCount; q++) update(board, quiets[q], ply, -bonus);
    }

    private static void update(Board board, int move, int ply, int bonus) {
        int k = key(board, Move.from(move), Move.to(move));
        for (int back = 1; back <= 2; back++) {
            if (ply >= back && line[ply - back] >= 0) {
                int i = line[ply - back] * KEYS + k;
                cont[i] += bonus - cont[i] * Math.abs(bonus) / 16_384;
            }
        }
    }

    static void node(boolean hasTtMove, int kind, int moves, int moveIndex) {
        outcome[hasTtMove ? 1 : 0][kind]++;
        generated[0] += moves;
        searched[0] += moveIndex;
    }

    private static void close() {
        try {
            out.close();
            StringBuilder s = new StringBuilder();
            for (int t = 0; t < 2; t++) {
                for (int k = 0; k < 7; k++) s.append(outcome[t][k]).append(',');
            }
            s.append(generated[0]).append(',').append(searched[0]).append('\n');
            Files.writeString(Path.of(System.getProperty("d2.out") + ".nodes"), s.toString());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private D2Probe() {
    }
}
