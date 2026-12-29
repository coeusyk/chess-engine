package coeusyk.game.chess.core.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;

import java.util.List;

/**
 * Interface for Syzygy endgame tablebase probing.
 * Implementations may use local files, online APIs, or return no-op results.
 */
public interface SyzygyProber {

    /**
     * Probe the WDL (Win/Draw/Loss) table for the given position.
     * Used during search to guide decisions.
     *
     * @param board the current board position
     * @return WDL result, or {@link WDLResult#INVALID} if probing is unavailable
     */
    WDLResult probeWDL(Board board);

    /**
     * Probe the DTZ (Distance To Zeroing) table for the given position.
     * Used at the root to select the optimal move.
     *
     * @param board the current board position
     * @return DTZ result with best move, or {@link DTZResult#INVALID} if probing is unavailable
     */
    DTZResult probeDTZ(Board board);

    /**
     * Ranks the root moves with the tables and removes all but those of the best rank. A search calls it once, before
     * its first iteration.
     *
     * @param board the root position; left as it was
     * @param moves the legal root moves the search may play
     * @return false when nothing was ranked: the moves are unchanged and the search asks {@link #probeDTZ} at the root
     */
    default boolean rankRootMoves(Board board, List<Move> moves) {
        return false;
    }

    /**
     * @return true if this prober is initialized and can attempt probing
     */
    boolean isAvailable();

    /**
     * @return the maximum number of pieces for which probing should be attempted
     */
    default int getPieceLimit() {
        return 5;
    }

    /**
     * @return false if the search is to probe only at the root and never at interior nodes: a probe can block (for
     *         example a network request), or the tables are meant for the root only
     */
    default boolean allowsInteriorProbing() {
        return true;
    }
}
