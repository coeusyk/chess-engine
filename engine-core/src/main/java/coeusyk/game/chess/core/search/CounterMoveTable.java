package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;

import java.util.Arrays;

/**
 * Countermove table: for the previous move, identified by the colour and type of the piece that made it and its
 * destination square, the one quiet move that last caused a beta cutoff in reply. {@link MoveOrderer} tries that move
 * after the killers and before the other quiets.
 *
 * <p>A table is plain data owned by one {@link QuietHistory}, so it has the lifetime of the quiet history: one per
 * search thread, injected into each new {@link Searcher} and cleared on {@code ucinewgame}. The table is one flat
 * primitive array and an update is one store, so the search allocates nothing for it.
 */
final class CounterMoveTable {

    /** Twelve piece rows (six types, two colours) by 64 destination squares. */
    static final int SLOTS = 12 * 64;

    private final int[] table = new int[SLOTS];

    CounterMoveTable() {
        clear();
    }

    /**
     * The slot of a previous move, from the piece that made it (read before the move was made) and its destination.
     * Returns -1 for no piece or a square off the board, which gives no countermove.
     */
    static int slot(int movedPiece, int to) {
        int type = Piece.type(movedPiece);
        if (type < Piece.Pawn || type > Piece.King || to < 0 || to >= 64) {
            return -1;
        }
        int colour = Piece.color(movedPiece) == Piece.Black ? 6 : 0;
        return ((type - 1) + colour) * 64 + to;
    }

    /** The stored reply for {@code slot}, or {@link Move#NONE}. A negative slot (no previous move) gives none. */
    int get(int slot) {
        return slot < 0 ? Move.NONE : table[slot];
    }

    /** Records {@code move} as the reply to {@code slot}. A negative slot is ignored. */
    void store(int slot, int move) {
        if (slot >= 0) {
            table[slot] = move;
        }
    }

    /** Forgets every reply, for a new game or a changed evaluator. */
    void clear() {
        Arrays.fill(table, Move.NONE);
    }

    /** True when at least one reply is stored. For tests. */
    boolean hasEntries() {
        for (int move : table) {
            if (move != Move.NONE) {
                return true;
            }
        }
        return false;
    }
}
