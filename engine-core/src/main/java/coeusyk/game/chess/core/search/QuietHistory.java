package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;

import java.util.Arrays;

/**
 * Quiet-move history that belongs to a game, not to one {@code go}. One row per piece type (or per side and piece
 * type when {@link #SIDE_AWARE} is on), one column per target square.
 *
 * <p>Updates use the gravity form {@code h += bonus - h * |bonus| / MAX}, so every entry stays inside
 * {@code [-MAX, MAX]} however long the table lives, and a quiet that is searched before the cutoff move is
 * penalised with the same magnitude. {@link #MAX} is far below the killer bonus in {@link MoveOrderer}, so
 * history can reorder quiets among themselves but never above a killer, a capture or a table move.
 *
 * <p>A table is plain data touched only by the thread that owns the searcher using it. The UCI layer keeps one per
 * search thread, hands it to each new {@link Searcher}, and clears it on {@code ucinewgame}. A {@link Searcher}
 * that is never given one builds its own, so benches and tests see a fresh table, as before.
 */
public final class QuietHistory {

    /** Rows: 7 slots per side, indexed by piece type 1..6 (slot 0 unused). */
    static final int ROWS = 14;
    static final int SQUARES = 64;
    /** Bound of every entry. */
    public static final int MAX = 16_384;
    private static final int BONUS_PER_DEPTH = 170;
    private static final int BONUS_OFFSET = 87;
    private static final int BONUS_CAP = 1_500;

    /**
     * Whether White and Black pieces get separate rows. Off by default: with separate rows the cold depth 12 search
     * of the plies 97 to 123 game loses the mates at plies 107 and 111, and a table warmed with the game history
     * loses the mate at every ply from 105 to 111 (see #352 and the Phase 22 dev entry). Sharing one row per piece
     * type, as the old table did, keeps all of them. Flip it to measure the side-aware arm; the row layout and the
     * tests follow the constant.
     */
    static final boolean SIDE_AWARE = false;

    private final int[][] table = new int[ROWS][SQUARES];

    /** The backing rows, in the shape {@link MoveOrderer} reads. */
    int[][] table() {
        return table;
    }

    /** Row of a moving piece: its type, offset by 7 for Black. */
    static int row(int movingPiece) {
        int type = Piece.type(movingPiece);
        return SIDE_AWARE && Piece.color(movingPiece) == Piece.Black ? type + 7 : type;
    }

    /** Rows a lookup can reach through {@link #row}: the piece types 1 to 6, doubled when {@link #SIDE_AWARE}. */
    static final int USED_ROWS = SIDE_AWARE ? ROWS : 7;

    /** A buffer of the shape {@link #copyTo} fills, for a caller that keeps a copy of the table per ply. */
    static int[][] newSnapshot() {
        return new int[USED_ROWS][SQUARES];
    }

    /** Copies the reachable rows into {@code dst}, so the copy orders moves as the table did at this moment. */
    void copyTo(int[][] dst) {
        for (int r = 0; r < USED_ROWS; r++) {
            System.arraycopy(table[r], 0, dst[r], 0, SQUARES);
        }
    }

    /** Forgets everything, for a new game or a changed evaluator. */
    public void clear() {
        for (int[] row : table) {
            Arrays.fill(row, 0);
        }
    }

    /** The history bonus for a cutoff found at {@code depth}. */
    static int bonus(int depth) {
        return Math.max(0, Math.min(BONUS_PER_DEPTH * depth - BONUS_OFFSET, BONUS_CAP));
    }

    /** Raises the entry for {@code move}, which has not been made on {@code board} yet or has been unmade again. */
    void reward(Board board, int move, int depth) {
        update(board, move, bonus(depth));
    }

    /** Lowers the entry for a quiet that was searched and did not cut. */
    void penalize(Board board, int move, int depth) {
        update(board, move, -bonus(depth));
    }

    private void update(Board board, int move, int signedBonus) {
        int movingPiece = board.getPiece(Move.from(move));
        int type = Piece.type(movingPiece);
        int to = Move.to(move);
        if (type <= 0 || type > 6 || to < 0 || to >= SQUARES) {
            return;
        }
        int[] row = table[row(movingPiece)];
        row[to] += signedBonus - row[to] * Math.abs(signedBonus) / MAX;
    }

    /** Direct entry access for tests. */
    int get(int row, int square) {
        return table[row][square];
    }

    /** Direct update for tests that need no board. */
    void updateRaw(int row, int square, int signedBonus) {
        table[row][square] += signedBonus - table[row][square] * Math.abs(signedBonus) / MAX;
    }
}
