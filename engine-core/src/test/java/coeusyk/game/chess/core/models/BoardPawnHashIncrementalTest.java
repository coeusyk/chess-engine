package coeusyk.game.chess.core.models;

import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The pawn Zobrist key is maintained incrementally by make/unmake. After every operation of a deterministic
 * random walk it must equal the key recomputed from the pawn bitboards, and unmaking back to the root must restore
 * the root key. The walks cover promotions, en passant, castling, captures of pawns and null moves.
 */
class BoardPawnHashIncrementalTest {

    private static final String[] ROOTS = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "r3k2r/1P4P1/8/8/8/8/1p4p1/R3K2R w KQkq - 0 1",
        "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "4k3/pppppppp/8/8/8/8/PPPPPPPP/4K3 w - - 0 1",
    };

    private static final int WALKS_PER_ROOT = 40;
    private static final int STEPS_PER_WALK = 400;
    private static final long SEED = 20261209L;

    @Test
    void incrementalKeyEqualsFullRecomputeAfterEveryMakeUnmakeAndNullMove() {
        Random rng = new Random(SEED);
        int promotions = 0, enPassant = 0, castling = 0, pawnCaptures = 0, nullMoves = 0, unmakes = 0;

        for (String root : ROOTS) {
            for (int walk = 0; walk < WALKS_PER_ROOT; walk++) {
                Board board = new Board(root);
                board.setSearchMode(true);
                long rootKey = board.getPawnZobristHash();
                assertEquals(board.recomputePawnZobristHash(), rootKey, "FEN load: " + root);

                long[] keyBefore = new long[STEPS_PER_WALK];
                Board.NullMoveState[] nullState = new Board.NullMoveState[STEPS_PER_WALK];
                int depth = 0;
                int[] moves = new int[256];

                for (int step = 0; step < STEPS_PER_WALK; step++) {
                    int roll = rng.nextInt(10);
                    if (roll < 2 && depth > 0) {
                        depth--;
                        if (nullState[depth] != null) {
                            board.unmakeNullMove(nullState[depth]);
                        } else {
                            board.unmakeMove();
                        }
                        unmakes++;
                        assertEquals(keyBefore[depth], board.getPawnZobristHash(), "after unmake, " + root);
                    } else if (roll == 2 && !board.isActiveColorInCheck()) {
                        keyBefore[depth] = board.getPawnZobristHash();
                        nullState[depth++] = board.makeNullMove();
                        nullMoves++;
                        assertEquals(keyBefore[depth - 1], board.getPawnZobristHash(), "null move leaves the key");
                    } else {
                        int count = MovesGenerator.generate(board, moves);
                        if (count == 0) {
                            if (depth == 0) break;
                            depth--;
                            if (nullState[depth] != null) {
                                board.unmakeNullMove(nullState[depth]);
                            } else {
                                board.unmakeMove();
                            }
                            continue;
                        }
                        int move = moves[rng.nextInt(count)];
                        if (Move.isPromotion(move)) promotions++;
                        if (Move.isEnPassant(move)) enPassant++;
                        if (Move.isCastling(move)) castling++;
                        int target = board.getPiece(Move.to(move));
                        if (target != Piece.None && Piece.type(target) == Piece.Pawn) pawnCaptures++;
                        keyBefore[depth] = board.getPawnZobristHash();
                        nullState[depth++] = null;
                        board.makeMove(move);
                    }
                    assertEquals(board.recomputePawnZobristHash(), board.getPawnZobristHash(),
                        "incremental != recompute, " + root + " walk " + walk + " step " + step);
                    if (step % 16 == 0) {
                        assertEquals(new Board(board.toFen()).getPawnZobristHash(), board.getPawnZobristHash(),
                            "incremental != FEN rebuild, " + root + " walk " + walk + " step " + step);
                    }
                }

                while (depth > 0) {
                    depth--;
                    if (nullState[depth] != null) {
                        board.unmakeNullMove(nullState[depth]);
                    } else {
                        board.unmakeMove();
                    }
                    assertEquals(keyBefore[depth], board.getPawnZobristHash(), "unwinding, " + root);
                }
                assertEquals(rootKey, board.getPawnZobristHash(), "back at the root, " + root);
            }
        }

        assertTrue(promotions > 0, "no promotion was played");
        assertTrue(enPassant > 0, "no en passant capture was played");
        assertTrue(castling > 0, "no castling move was played");
        assertTrue(pawnCaptures > 0, "no pawn was captured");
        assertTrue(nullMoves > 0, "no null move was played");
        assertTrue(unmakes > 0, "no unmake was exercised");
    }
}
