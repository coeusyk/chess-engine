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
    // Per-instance scratch arrays for exact stable 3-way partition in orderMoves (non-re-entrant).
    private final int[] posMoves = new int[MOVE_BUFFER_SIZE];
    private final int[] posScores = new int[MOVE_BUFFER_SIZE];
    private final int[] zeroMoves = new int[MOVE_BUFFER_SIZE];
    private final int[] negMoves = new int[MOVE_BUFFER_SIZE];
    private final int[] negScores = new int[MOVE_BUFFER_SIZE];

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
        if (moveCount <= 1) {
            // The search reads this slot to decide whether a capture is losing. Without the write it still holds an
            // earlier sibling's score, and a node's only legal capture can be pruned (#415).
            scoringBufferForPly(ply)[0] = 0;
            return;
        }

        int[] scoringBuffer = scoringBufferForPly(ply);

        for (int i = 0; i < moveCount; i++) {
            scoringBuffer[i] = scoreMove(board, moves[i], ply, ttMoveInt, killerMoves, historyHeuristic);
        }

        sortStableDescending(moves, scoringBuffer, moveCount);
    }

    /**
     * Exact stable descending sort matching insertion sort, avoiding O(N^2) shifting of
     * zero-score quiet moves. Partitions into (> 0), (== 0), and (< 0), insertion-sorting
     * only the strictly positive and strictly negative slices while preserving relative
     * order of equal scores (including all zeros).
     */
    void sortStableDescending(int[] moves, int[] scores, int count) {
        int pCount = 0;
        int zCount = 0;
        int nCount = 0;
        for (int i = 0; i < count; i++) {
            int s = scores[i];
            int m = moves[i];
            if (s > 0) {
                int j = pCount - 1;
                while (j >= 0 && posScores[j] < s) {
                    posScores[j + 1] = posScores[j];
                    posMoves[j + 1] = posMoves[j];
                    j--;
                }
                posScores[j + 1] = s;
                posMoves[j + 1] = m;
                pCount++;
            } else if (s == 0) {
                zeroMoves[zCount++] = m;
            } else {
                int j = nCount - 1;
                while (j >= 0 && negScores[j] < s) {
                    negScores[j + 1] = negScores[j];
                    negMoves[j + 1] = negMoves[j];
                    j--;
                }
                negScores[j + 1] = s;
                negMoves[j + 1] = m;
                nCount++;
            }
        }
        int out = 0;
        for (int i = 0; i < pCount; i++) {
            moves[out] = posMoves[i];
            scores[out] = posScores[i];
            out++;
        }
        for (int i = 0; i < zCount; i++) {
            moves[out] = zeroMoves[i];
            scores[out] = 0;
            out++;
        }
        for (int i = 0; i < nCount; i++) {
            moves[out] = negMoves[i];
            scores[out] = negScores[i];
            out++;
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
        return historyHeuristic[row][Move.to(move)];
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
