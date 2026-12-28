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

    /**
     * Coloured pieces times target squares. A move in the continuation history is one of these keys. The table holds one
     * entry for each pair of an earlier and a current move. It serves both offsets: the move one ply back is the
     * opponent's and the move two plies back is the mover's own, so the two never meet in one entry.
     */
    static final int KEYS = 12 * SQUARES;

    /** The key where there is no earlier move: above the root, and for a null move. */
    static final int NO_MOVE = -1;

    /**
     * Created by the first search that uses it, so a history that is replaced before a search costs nothing. Like
     * {@link #table}, it has no synchronization: a history belongs to one search thread.
     */
    private short[] continuation;

    /** The first key of each piece id. A table and not a computation, because every made move and every scored quiet asks. */
    private static final int[] FIRST_KEY = new int[(Piece.Black | Piece.King) + 1];

    static {
        for (int type = Piece.Pawn; type <= Piece.King; type++) {
            FIRST_KEY[Piece.White | type] = (type - 1) * SQUARES;
            FIRST_KEY[Piece.Black | type] = (type + 5) * SQUARES;
        }
    }

    /** The key of a move of {@code piece} to {@code to}. A promotion counts as a move of the pawn. */
    static int key(int piece, int to) {
        return FIRST_KEY[piece] + to;
    }

    /** The continuation entries, indexed {@code earlier * KEYS + current}. */
    short[] continuation() {
        if (continuation == null) {
            continuation = new short[KEYS * KEYS];
        }
        return continuation;
    }

    short[] continuationForTesting() {
        return continuation;
    }

    /** Raises {@code move} after the move one ply back and after the move two plies back. Both may be {@link #NO_MOVE}. */
    void rewardContinuation(Board board, int move, int onePlyBack, int twoPliesBack, int depth) {
        updateContinuation(board, move, onePlyBack, twoPliesBack, bonus(depth));
    }

    /** Lowers the same two entries for a quiet that was searched and did not cut. */
    void penalizeContinuation(Board board, int move, int onePlyBack, int twoPliesBack, int depth) {
        updateContinuation(board, move, onePlyBack, twoPliesBack, -bonus(depth));
    }

    /** {@code move} is a legal quiet that is not on the board yet, so its piece and squares need no check. */
    private void updateContinuation(Board board, int move, int onePlyBack, int twoPliesBack, int signedBonus) {
        short[] entries = continuation();
        int current = key(board.getPiece(Move.from(move)), Move.to(move));
        if (onePlyBack != NO_MOVE) {
            int i = onePlyBack * KEYS + current;
            entries[i] += signedBonus - entries[i] * Math.abs(signedBonus) / MAX;
        }
        if (twoPliesBack != NO_MOVE) {
            int i = twoPliesBack * KEYS + current;
            entries[i] += signedBonus - entries[i] * Math.abs(signedBonus) / MAX;
        }
    }

    /** Forgets everything, for a new game or a changed evaluator. */
    public void clear() {
        for (int[] row : table) {
            Arrays.fill(row, 0);
        }
        if (continuation != null) {
            Arrays.fill(continuation, (short) 0);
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
