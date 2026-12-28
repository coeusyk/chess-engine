package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;

import java.util.List;

public class MoveOrderer {
    private static final int MAX_SEARCH_PLY = 128;
    private static final int MOVE_BUFFER_SIZE = 256;
    private static final int TT_MOVE_BONUS = 2_000_000;
    private static final int CAPTURE_BASE = 1_000_000;
    private static final int LOSING_CAPTURE_BASE = -100_000;
    private static final int KILLER_1_BONUS = 900_000;
    private static final int KILLER_2_BONUS = 800_000;

    private static final int[] PIECE_VALUES = {
            0,   // None
            100, // Pawn
            320, // Knight
            330, // Bishop
            500, // Rook
            900, // Queen
            10_000 // King
    };

    private final StaticExchangeEvaluator staticExchangeEvaluator = new StaticExchangeEvaluator();

    // Per-instance scoring buffer avoids allocating ScoredMove objects per orderMoves call.
    // Each Searcher owns exactly one MoveOrderer and never shares it across threads.
    // Package-private so Searcher can read the ordering metadata for its active ply.
    // One score vector per active DFS ply. A child order must not overwrite the
    // parent's metadata before the parent reaches its next move.
    private final int[][] scoringBuffers = new int[MAX_SEARCH_PLY][MOVE_BUFFER_SIZE];

    int[] scoringBufferForPly(int ply) {
        return scoringBuffers[Math.max(0, Math.min(ply, MAX_SEARCH_PLY - 1))];
    }

    public List<Move> orderMoves(
            Board board,
            List<Move> moves,
            int ply,
            Move ttMove,
            Move[][] killerMoves,
            int[][] historyHeuristic
    ) {
        int n = moves.size();
        if (n <= 1) return moves;

        int[] scoringBuffer = scoringBufferForPly(ply);

        // Score all moves into the pre-allocated buffer.
        for (int i = 0; i < n; i++) {
            scoringBuffer[i] = scoreMove(board, moves.get(i), ply, ttMove, killerMoves, historyHeuristic);
        }

        // Insertion sort descending by score, applied in-place on the moves list.
        // Insertion sort outperforms Arrays.sort for the typical N<40 move counts.
        for (int i = 1; i < n; i++) {
            int score = scoringBuffer[i];
            Move move  = moves.get(i);
            int j = i - 1;
            while (j >= 0 && scoringBuffer[j] < score) {
                scoringBuffer[j + 1] = scoringBuffer[j];
                moves.set(j + 1, moves.get(j));
                j--;
            }
            scoringBuffer[j + 1] = score;
            moves.set(j + 1, move);
        }

        return moves; // same reference, now sorted descending
    }

    int scoreMove(
            Board board,
            Move move,
            int ply,
            Move ttMove,
            Move[][] killerMoves,
            int[][] historyHeuristic
    ) {
        if (ttMove != null && sameMove(move, ttMove)) {
            return TT_MOVE_BONUS;
        }

        if (isCapture(board, move)) {
            int seeScore = staticExchangeEvaluator.evaluate(board, move);
            if (seeScore < 0) {
                return LOSING_CAPTURE_BASE + seeScore;
            }
            return CAPTURE_BASE + mvvLvaScore(board, move) + Math.min(seeScore, 10_000);
        }

        if (killerMoves[ply][0] != null && sameMove(move, killerMoves[ply][0])) {
            return KILLER_1_BONUS;
        }

        if (killerMoves[ply][1] != null && sameMove(move, killerMoves[ply][1])) {
            return KILLER_2_BONUS;
        }

        int movingPiece = board.getPiece(move.startSquare);
        int row = QuietHistory.row(movingPiece);
        if (Piece.type(movingPiece) <= 0 || row >= historyHeuristic.length) {
            return 0;
        }
        return historyHeuristic[row][move.targetSquare];
    }

    boolean isCapture(Board board, Move move) {
        return "en-passant".equals(move.reaction) || board.getPiece(move.targetSquare) != Piece.None;
    }

    private int mvvLvaScore(Board board, Move move) {
        int attackerPiece = board.getPiece(move.startSquare);
        int attackerValue = PIECE_VALUES[Piece.type(attackerPiece)];

        int victimValue;
        if ("en-passant".equals(move.reaction)) {
            victimValue = PIECE_VALUES[Piece.Pawn];
        } else {
            int victimPiece = board.getPiece(move.targetSquare);
            victimValue = PIECE_VALUES[Piece.type(victimPiece)];
        }

        return (victimValue * 16) - attackerValue;
    }

    boolean sameMove(Move a, Move b) {
        if (a.startSquare != b.startSquare || a.targetSquare != b.targetSquare) {
            return false;
        }

        if (a.reaction == null) {
            return b.reaction == null;
        }

        return a.reaction.equals(b.reaction);
    }

    // ==================== Packed-int overloads for the search hot path ====================

    /**
     * Orders moves in the int[] buffer in-place, descending by score, using
     * packed-int move encoding. No Move objects are allocated.
     *
     * @param moves       packed-int move buffer (only [0, moveCount) is valid)
     * @param moveCount   number of valid moves in the buffer
     * @param ttMoveInt   TT-best move as a packed int, or {@link Move#NONE}
     * @param killerMoves packed-int killer table [ply][2], sentinel = {@link Move#NONE}
     */
    public void orderMoves(
            Board board,
            int[] moves,
            int moveCount,
            int ply,
            int ttMoveInt,
            int[][] killerMoves,
            int[][] historyHeuristic
    ) {
        orderMoves(board, moves, moveCount, ply, ttMoveInt, killerMoves, historyHeuristic, null,
                QuietHistory.NO_MOVE, QuietHistory.NO_MOVE);
    }

    /**
     * The same order, with the continuation history added to the score of every quiet that is neither the table move nor a
     * killer. The three histories together stay within 3 * 16384, far below a killer and above a losing capture.
     *
     * @param continuation {@link QuietHistory#continuation()}, or null when it is not used
     * @param onePlyBack   key of the opponent's last move, or {@link QuietHistory#NO_MOVE}
     * @param twoPliesBack key of the mover's own last move, or {@link QuietHistory#NO_MOVE}
     */
    void orderMoves(
            Board board,
            int[] moves,
            int moveCount,
            int ply,
            int ttMoveInt,
            int[][] killerMoves,
            int[][] historyHeuristic,
            short[] continuation,
            int onePlyBack,
            int twoPliesBack
    ) {
        if (moveCount <= 1) {
            // The search reads this slot to decide whether a capture is losing. Without the write it still holds an
            // earlier sibling's score, and a node's only legal capture can be pruned (#415).
            scoringBufferForPly(ply)[0] = 0;
            return;
        }

        int[] scoringBuffer = scoringBufferForPly(ply);

        // The first entry of the row of each earlier move, negative where there is none.
        int rowOneBack = continuation == null ? -1 : onePlyBack * QuietHistory.KEYS;
        int rowTwoBack = continuation == null ? -1 : twoPliesBack * QuietHistory.KEYS;
        for (int i = 0; i < moveCount; i++) {
            scoringBuffer[i] = scoreMove(board, moves[i], ply, ttMoveInt, killerMoves, historyHeuristic, continuation,
                    rowOneBack, rowTwoBack);
        }

        // Insertion sort descending by score.
        for (int i = 1; i < moveCount; i++) {
            int score = scoringBuffer[i];
            int move  = moves[i];
            int j = i - 1;
            while (j >= 0 && scoringBuffer[j] < score) {
                scoringBuffer[j + 1] = scoringBuffer[j];
                moves[j + 1] = moves[j];
                j--;
            }
            scoringBuffer[j + 1] = score;
            moves[j + 1] = move;
        }
    }

    /**
     * Variant that uses int[][] killerMoves but still operates on a List&lt;Move&gt;.
     * Used by searchRoot which still iterates a legacy ArrayList but shares the
     * killer table with alphaBeta.
     */
    public List<Move> orderMoves(
            Board board,
            List<Move> moves,
            int ply,
            Move ttMove,
            int[][] killerMovesInt,
            int[][] historyHeuristic
    ) {
        int n = moves.size();
        if (n <= 1) return moves;

        int[] scoringBuffer = scoringBufferForPly(ply);

        for (int i = 0; i < n; i++) {
            scoringBuffer[i] = scoreMove(board, moves.get(i), ply, ttMove, killerMovesInt, historyHeuristic);
        }

        for (int i = 1; i < n; i++) {
            int score = scoringBuffer[i];
            Move move  = moves.get(i);
            int j = i - 1;
            while (j >= 0 && scoringBuffer[j] < score) {
                scoringBuffer[j + 1] = scoringBuffer[j];
                moves.set(j + 1, moves.get(j));
                j--;
            }
            scoringBuffer[j + 1] = score;
            moves.set(j + 1, move);
        }

        return moves;
    }

    int scoreMove(
            Board board,
            int move,
            int ply,
            int ttMoveInt,
            int[][] killerMoves,
            int[][] historyHeuristic
    ) {
        return scoreMove(board, move, ply, ttMoveInt, killerMoves, historyHeuristic, null, -1, -1);
    }

    private int scoreMove(
            Board board,
            int move,
            int ply,
            int ttMoveInt,
            int[][] killerMoves,
            int[][] historyHeuristic,
            short[] continuation,
            int rowOneBack,
            int rowTwoBack
    ) {
        if (ttMoveInt != Move.NONE && move == ttMoveInt) {
            return TT_MOVE_BONUS;
        }

        if (isCapture(board, move)) {
            int seeScore = staticExchangeEvaluator.evaluate(board, move);
            if (seeScore < 0) {
                return LOSING_CAPTURE_BASE + seeScore;
            }
            return CAPTURE_BASE + mvvLvaScore(board, move) + Math.min(seeScore, 10_000);
        }

        if (killerMoves[ply][0] != Move.NONE && killerMoves[ply][0] == move) {
            return KILLER_1_BONUS;
        }
        if (killerMoves[ply][1] != Move.NONE && killerMoves[ply][1] == move) {
            return KILLER_2_BONUS;
        }

        int movingPiece = board.getPiece(Move.from(move));
        int row = QuietHistory.row(movingPiece);
        if (Piece.type(movingPiece) <= 0 || row >= historyHeuristic.length) {
            return 0;
        }
        int to = Move.to(move);
        int score = historyHeuristic[row][to];
        if (rowOneBack >= 0) {
            score += continuation[rowOneBack + QuietHistory.key(movingPiece, to)];
        }
        if (rowTwoBack >= 0) {
            score += continuation[rowTwoBack + QuietHistory.key(movingPiece, to)];
        }
        return score;
    }

    /** isCapture overload for packed-int moves. */
    boolean isCapture(Board board, int move) {
        return Move.isEnPassant(move) || board.getPiece(Move.to(move)) != Piece.None;
    }

    private int mvvLvaScore(Board board, int move) {
        int attackerValue = PIECE_VALUES[Piece.type(board.getPiece(Move.from(move)))];
        int victimValue = Move.isEnPassant(move)
                ? PIECE_VALUES[Piece.Pawn]
                : PIECE_VALUES[Piece.type(board.getPiece(Move.to(move)))];
        return (victimValue * 16) - attackerValue;
    }

    private int scoreMove(
            Board board,
            Move move,
            int ply,
            Move ttMove,
            int[][] killerMovesInt,
            int[][] historyHeuristic
    ) {
        if (ttMove != null && sameMove(move, ttMove)) {
            return TT_MOVE_BONUS;
        }

        if (isCapture(board, move)) {
            int seeScore = staticExchangeEvaluator.evaluate(board, move);
            if (seeScore < 0) {
                return LOSING_CAPTURE_BASE + seeScore;
            }
            return CAPTURE_BASE + mvvLvaScore(board, move) + Math.min(seeScore, 10_000);
        }

        int packedMove = move.pack();
        if (killerMovesInt[ply][0] != Move.NONE && killerMovesInt[ply][0] == packedMove) {
            return KILLER_1_BONUS;
        }
        if (killerMovesInt[ply][1] != Move.NONE && killerMovesInt[ply][1] == packedMove) {
            return KILLER_2_BONUS;
        }

        int movingPiece = board.getPiece(move.startSquare);
        int row = QuietHistory.row(movingPiece);
        if (Piece.type(movingPiece) <= 0 || row >= historyHeuristic.length) {
            return 0;
        }
        return historyHeuristic[row][move.targetSquare];
    }
}
