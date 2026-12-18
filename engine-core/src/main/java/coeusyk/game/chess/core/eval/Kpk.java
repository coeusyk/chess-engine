package coeusyk.game.chess.core.eval;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;

/**
 * Exact win or draw knowledge for king and pawn against king.
 *
 * <p>The table answers one question: does the side with the pawn win with best play. It holds no distance to mate or
 * to the next pawn move, and it ignores the fifty-move clock and repetitions. Those draws, stalemate and mate stay
 * with the search.
 *
 * <p>{@code kpk.bin} holds one bit per position: 2 sides to move x 24 pawn squares x 64 x 64 king squares. It is
 * written by {@code KpkTest.main}, and the same test class compares it with a fresh solution.
 */
public final class Kpk {

    /**
     * Added to the ordinary evaluation of a won ending, which keeps its own gradient (king and pawn placement, passed
     * pawn rank). The value is bounded from both sides: a won ending must stay above 0, and below every queen ending,
     * otherwise the search would prefer to keep the pawn. {@code KpkTest} checks both bounds.
     */
    static final int WIN_BONUS = 400;

    private static final long PAWN_RANKS = 0x00FFFFFFFFFFFF00L;

    /** Index from {@link #word}, bit = square of the king without a pawn. A set bit is a win. */
    private static final long[] WINS = load();

    private Kpk() {}

    /**
     * Corrects a White-positive score when the position is king and pawn against king: 0 for a draw, the score moved
     * by {@link #WIN_BONUS} for a win. Every other position returns {@code score} unchanged.
     */
    public static int adjust(long occupied, long whiteKing, long blackKing, long whitePawns, long blackPawns,
                             boolean whiteToMove, int score) {
        if (Long.bitCount(occupied) != 3) return score;
        long pawn = whitePawns | blackPawns;
        if (Long.bitCount(pawn) != 1 || (pawn & PAWN_RANKS) == 0 || whiteKing == 0 || blackKing == 0) return score;

        // The table has a1 = 0 and the pawn moving up on files a to d. The engine has a8 = 0.
        boolean white = whitePawns != 0;
        int flip = white ? 56 : 0;
        int pawnSq = Long.numberOfTrailingZeros(pawn) ^ flip;
        if ((pawnSq & 7) > 3) {
            flip ^= 7;
            pawnSq ^= 7;
        }
        int strongKing = Long.numberOfTrailingZeros(white ? whiteKing : blackKing) ^ flip;
        int weakKing = Long.numberOfTrailingZeros(white ? blackKing : whiteKing) ^ flip;

        boolean win = (WINS[word(whiteToMove == white, pawnSq, strongKing)] >>> weakKing & 1L) != 0;
        if (!win) return 0;
        return white ? score + WIN_BONUS : score - WIN_BONUS;
    }

    /** True when the position is king and pawn against king and a draw with best play. */
    public static boolean drawn(long occupied, long whiteKing, long blackKing, long whitePawns, long blackPawns,
                                boolean whiteToMove) {
        // A score of 1 comes back as 0 only for a draw: a win moves it by WIN_BONUS, anything else keeps it.
        return adjust(occupied, whiteKing, blackKing, whitePawns, blackPawns, whiteToMove, 1) == 0;
    }

    /** Word of the table for a pawn on files a to d and ranks 2 to 7. */
    static int word(boolean strongToMove, int pawnSq, int strongKing) {
        int pawnIndex = ((pawnSq >> 3) - 1) * 4 + (pawnSq & 7);
        return ((strongToMove ? 24 : 0) + pawnIndex) * 64 + strongKing;
    }

    private static long[] load() {
        long[] wins = new long[2 * 24 * 64];
        try (InputStream in = Kpk.class.getResourceAsStream("kpk.bin")) {
            if (in == null) throw new IllegalStateException("kpk.bin is missing from the class path");
            ByteBuffer.wrap(in.readAllBytes()).asLongBuffer().get(wins);
        } catch (IOException e) {
            throw new UncheckedIOException("kpk.bin cannot be read", e);
        }
        return wins;
    }
}
