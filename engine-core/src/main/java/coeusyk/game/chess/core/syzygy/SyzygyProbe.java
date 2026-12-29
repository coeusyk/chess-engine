/*
 * Translated from src/tbprobe.c of Fathom (https://github.com/jdart1/Fathom, commit c9c6fef0).
 *
 * Copyright (c) 2013-2018 Ronald de Man
 * Copyright (c) 2015 basil00
 * Modifications Copyright (c) 2016-2024 by Jon Dart
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
 * documentation files (the "Software"), to deal in the Software without restriction, including without limitation
 * the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
 * to permit persons to whom the Software is furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all copies or substantial portions of
 * the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
 * THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
 * CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
 * DEALINGS IN THE SOFTWARE.
 */
package coeusyk.game.chess.core.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;

/**
 * Probes Syzygy tables for one search thread: it resolves captures, en passant included, for WDL and searches one ply
 * where a DTZ table holds only the other side to move. Translated from probe_wdl, probe_ab and probe_dtz of Fathom's
 * src/tbprobe.c. Not thread safe; the {@link SyzygyTables} it reads are.
 *
 * <p>Both probes take a legal position, work on the given board with {@link Board#makeMove(int)} and
 * {@link Board#unmakeMove()} and leave it as it was. For a board in search mode they allocate nothing once the tables
 * they need are mapped.
 *
 * <p>The halfmove clock is ignored: the values are those of the position with a clock of 0.
 */
public final class SyzygyProbe {

    /**
     * No answer: the position has castling rights or more pieces than the largest table, or a table it needs is missing
     * or unreadable. It is never to be read as a draw.
     */
    public static final int FAILED = Integer.MIN_VALUE;

    /** The DTZ of a position whose best move zeroes the clock, by WDL value from -2 to 2. */
    private static final int[] WDL_TO_DTZ = { -1, -101, 0, 101, 1 };

    /** More than a probe can go deep: two quiet or pawn moves and a capture for every piece but the kings. */
    private static final int MAX_DEPTH = 16;

    private final SyzygyTables tables;
    private final int[][] moves = new int[MAX_DEPTH][256];
    private final int[] squares = new int[SyzygyTables.MAX_PIECES];
    /** Set by {@link #probeWdl}: the value comes from a winning capture, or from an en passant capture alone. */
    private boolean zeroingBest;

    public SyzygyProbe(SyzygyTables tables) {
        this.tables = tables;
    }

    /**
     * The result for the side to move: 2 a win, 1 a win that the fifty-move rule makes a draw, 0 a draw, -1 a loss that
     * the rule saves, -2 a loss; or {@link #FAILED}.
     */
    public int wdl(Board board) {
        return canProbe(board) ? probeWdl(board, 0) : FAILED;
    }

    /**
     * The distance to the next capture or pawn move in plies under best play, positive when the side to move wins and
     * negative when it loses, with 100 added to its size for a win or loss that the fifty-move rule draws; 0 for a
     * draw; or {@link #FAILED}. Mated is -1. It can be off by one, as the DTZ tables are.
     */
    public int dtz(Board board) {
        return canProbe(board) ? probeDtz(board, 0) : FAILED;
    }

    private boolean canProbe(Board board) {
        boolean[] castling = board.getCastlingAvailability();
        return !castling[0] && !castling[1] && !castling[2] && !castling[3]
                && Long.bitCount(board.getAllOccupancy()) <= tables.maxPieces();
    }

    private static boolean isCapture(Board board, int move) {
        return Move.isEnPassant(move) || board.getPiece(Move.to(move)) != Piece.None;
    }

    /** The value of a position reached by a capture, which therefore has no en passant capture: Fathom's probe_ab. */
    private int probeCaptures(Board board, int alpha, int beta, int depth) {
        int[] list = moves[depth];
        int count = MovesGenerator.generate(board, list);
        for (int i = 0; i < count; i++) {
            if (!isCapture(board, list[i])) continue;
            board.makeMove(list[i]);
            int reply = probeCaptures(board, -beta, -alpha, depth + 1);
            board.unmakeMove();
            if (reply == FAILED) return FAILED;
            if (-reply > alpha) {
                alpha = -reply;
                if (alpha >= beta) return alpha;
            }
        }
        int value = tables.lookup(board, squares, false, 0);
        return value == FAILED ? FAILED : Math.max(alpha, value);
    }

    /**
     * The tables hold no en passant rights, and where a capture is best their entry can be anything no larger than the
     * capture's value. So the captures are searched and compared with the entry.
     */
    private int probeWdl(Board board, int depth) {
        int[] list = moves[depth];
        int count = MovesGenerator.generate(board, list);
        int bestCapture = -3;
        int bestEnPassant = -3;
        boolean onlyEnPassant = true;
        for (int i = 0; i < count; i++) {
            int move = list[i];
            boolean enPassant = Move.isEnPassant(move);
            onlyEnPassant &= enPassant;
            if (!isCapture(board, move)) continue;
            board.makeMove(move);
            int reply = probeCaptures(board, -2, -bestCapture, depth + 1);
            board.unmakeMove();
            if (reply == FAILED) return FAILED;
            int value = -reply;
            if (value > bestCapture) {
                if (value == 2) {
                    zeroingBest = true;
                    return 2;
                }
                if (!enPassant) {
                    bestCapture = value;
                } else if (value > bestEnPassant) {
                    bestEnPassant = value;
                }
            }
        }

        int value = tables.lookup(board, squares, false, 0);
        if (value == FAILED) return FAILED;

        if (bestEnPassant > bestCapture) {
            if (bestEnPassant > value) {
                zeroingBest = true;
                return bestEnPassant;
            }
            bestCapture = bestEnPassant;
        }
        if (bestCapture >= value) {
            zeroingBest = bestCapture > 0;
            return bestCapture;
        }
        // Without the en passant right this is stalemate, but the capture is the only move and has to be played.
        if (bestEnPassant > -3 && value == 0 && onlyEnPassant && !board.isActiveColorInCheck()) {
            zeroingBest = true;
            return bestEnPassant;
        }
        zeroingBest = false;
        return value;
    }

    private int probeDtz(Board board, int depth) {
        int wdl = probeWdl(board, depth);
        if (wdl == FAILED || wdl == 0) return wdl;
        if (zeroingBest) return WDL_TO_DTZ[wdl + 2];

        int[] list = moves[depth];
        int count = MovesGenerator.generate(board, list);

        // A pawn move that keeps the win zeroes the clock at once.
        if (wdl > 0) {
            for (int i = 0; i < count; i++) {
                int move = list[i];
                if (isCapture(board, move) || Piece.type(board.getPiece(Move.from(move))) != Piece.Pawn) continue;
                board.makeMove(move);
                int reply = probeWdl(board, depth + 1);
                board.unmakeMove();
                if (reply == FAILED) return FAILED;
                if (-reply == wdl) return WDL_TO_DTZ[wdl + 2];
            }
        }

        int dtz = tables.lookup(board, squares, true, wdl);
        if (dtz == FAILED) return FAILED;
        if (dtz != SyzygyTables.OTHER_SIDE) return WDL_TO_DTZ[wdl + 2] + (wdl > 0 ? dtz : -dtz);

        // The table holds only the other side to move: take the best of the positions one quiet move on. Captures and
        // pawn moves are settled: winning ones above, and a losing side is no worse off than zeroing at once.
        int best = wdl > 0 ? Integer.MAX_VALUE : WDL_TO_DTZ[wdl + 2];
        for (int i = 0; i < count; i++) {
            int move = list[i];
            if (isCapture(board, move) || Piece.type(board.getPiece(Move.from(move))) == Piece.Pawn) continue;
            board.makeMove(move);
            int reply = probeDtz(board, depth + 1);
            boolean mates = reply == -1 && board.isActiveColorInCheck()
                    && !MovesGenerator.hasLegalMove(board, moves[depth + 1]);
            board.unmakeMove();
            if (reply == FAILED) return FAILED;
            int value = -reply;
            if (mates) {
                best = 1;
            } else if (wdl > 0) {
                if (value > 0 && value + 1 < best) best = value + 1;
            } else if (value - 1 < best) {
                best = value - 1;
            }
        }
        // Only a damaged table claims a win that no move keeps.
        return best == Integer.MAX_VALUE ? FAILED : best;
    }
}
