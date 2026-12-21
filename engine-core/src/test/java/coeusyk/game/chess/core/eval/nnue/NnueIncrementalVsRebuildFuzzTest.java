package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.util.ArrayList;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * ADR-004's named safety net: the incrementally-maintained NNUE accumulator must
 * exactly equal a from-scratch rebuild after every move, over random legal games
 * covering every move type (quiet, capture, en passant, castling, promotion,
 * promotion+capture, null move). A single mismatch here is the dominant NNUE bug
 * class (silent accumulator desync) — PRD §"Developer Tooling".
 *
 * <p>PR C-5 (issue #189): {@code GAMES}/{@code SEED} are overridable via system
 * properties — defaults unchanged (fixed seed, 40 games), so the default and
 * PR-blocking behavior is identical to before this change. The nightly workflow
 * overrides both ({@code -Dfuzz.seed=$(date +%s) -Dfuzz.games=<larger>}) for the
 * plan's "unfixed seed, larger game count" nightly-only variant (Task 4) — the seed
 * actually used is printed so a red nightly run is reproducible via
 * {@code -Dfuzz.seed=<logged value>}.
 */
class NnueIncrementalVsRebuildFuzzTest {

    private static final int GAMES = Integer.getInteger("fuzz.games", 40);
    private static final int PLIES_PER_GAME = 60;
    private static final long SEED = Long.getLong("fuzz.seed", 20260707L);

    /**
     * 8 is the historical width and never reaches a SIMD loop iteration on a 16-lane machine
     * ({@code loopBound(8) == 0}). 256 runs whole vector iterations; 264 adds a scalar tail
     * after them on 16- and 32-lane hardware (#269).
     */
    @ParameterizedTest(name = "width {0}, qa {1}, qb {2}, head {3}")
    @CsvSource({"8,127,64,v1", "256,127,64,v1", "264,127,64,v1", "256,1016,128,v1",
            "256,255,64,screlu8", "264,255,64,crelu8", "8,255,64,screlu8"})
    void incrementalAccumulatorMatchesFullRebuildOverRandomLegalGames(int width, int qa, int qb, String head) {
        System.out.println("[NnueFuzz] seed=" + SEED + " games=" + GAMES + " width=" + width + " qa=" + qa + " qb=" + qb
                + " head=" + head
                + " vectorAvailable=" + VectorCapabilities.AVAILABLE
                + " lanes=" + VectorCapabilities.PREFERRED_SHORT_LANES);
        requireVectorWhenQualified(width);
        // About eight times the QA 127 weight scale at QA 1016, same synthetic generator and seed.
        NnueNetwork network = switch (head) {
            case "screlu8" -> TestNetworks.syntheticV2(width, NnueNetwork.Activation.SCRELU, 8);
            case "crelu8" -> TestNetworks.syntheticV2(width, NnueNetwork.Activation.CRELU, 8);
            default -> TestNetworks.synthetic(width, qa, qb, 20 * qa / 127);
        };
        NnueEvaluator incremental = new NnueEvaluator(network);
        NnueEvaluator rebuildOracle = new NnueEvaluator(network);
        Random random = new Random(SEED);

        for (int game = 0; game < GAMES; game++) {
            Board board = new Board();
            incremental.reset(board);
            int pliesPlayed = 0;

            for (int ply = 0; ply < PLIES_PER_GAME; ply++) {
                ArrayList<Move> legalMoves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
                if (legalMoves.isEmpty()) {
                    break; // checkmate/stalemate reached — start a fresh game
                }

                if (ply % 7 == 0) {
                    incremental.onMakeNull();
                    Board.NullMoveState nullState = board.makeNullMove();
                    assertAccumulatorMatchesRebuild(incremental, rebuildOracle, network, board,
                            "game " + game + " ply " + ply + " (null move)");
                    incremental.onUnmakeNull();
                    board.unmakeNullMove(nullState);
                }

                Move move = legalMoves.get(random.nextInt(legalMoves.size()));
                board.makeMove(move);
                incremental.onMake(board, move.pack(), board.lastCapturedPiece());
                pliesPlayed++;

                assertAccumulatorMatchesRebuild(incremental, rebuildOracle, network, board,
                        "game " + game + " ply " + ply + " move " + move.pack());
            }

            // Unwind the whole game, verifying onUnmake also stays exact at every step.
            for (int i = 0; i < pliesPlayed; i++) {
                incremental.onUnmake();
                board.unmakeMove();
                assertAccumulatorMatchesRebuild(incremental, rebuildOracle, network, board,
                        "game " + game + " unwind step " + i);
            }
        }
    }

    /**
     * In the vector-qualified Maven build ({@code nnue.requireVector}) a missing incubator module
     * is a failure, not a silent scalar run. Without the property the scalar fallback stays a
     * supported configuration and the test still runs, just without SIMD coverage.
     */
    private static void requireVectorWhenQualified(int width) {
        if (!Boolean.getBoolean("nnue.requireVector")) {
            return;
        }
        assertTrue(VectorCapabilities.AVAILABLE,
                "nnue.requireVector is set but jdk.incubator.vector did not resolve; "
                        + "the wide-width cases would silently exercise only the scalar path");
        if (width >= 256) {
            assertTrue(width >= VectorCapabilities.PREFERRED_SHORT_LANES && VectorCapabilities.PREFERRED_SHORT_LANES > 0,
                    "width " + width + " must cover at least one vector register so the SIMD loop body runs");
        }
    }

    private static void assertAccumulatorMatchesRebuild(NnueEvaluator incremental, NnueEvaluator rebuildOracle,
                                                          NnueNetwork network, Board board, String context) {
        rebuildOracle.reset(board);
        assertArrayEquals(rebuildOracle.currentAccumulator(Piece.White), incremental.currentAccumulator(Piece.White),
                "white accumulator diverged from full rebuild at " + context);
        assertArrayEquals(rebuildOracle.currentAccumulator(Piece.Black), incremental.currentAccumulator(Piece.Black),
                "black accumulator diverged from full rebuild at " + context);
        // rebuildOracle shares the evaluator's vector-or-scalar dispatch, so a vector bug would
        // appear on both sides and cancel. This oracle is plain scalar code, independent of it.
        assertArrayEquals(scalarRebuild(network, board, Piece.White), incremental.currentAccumulator(Piece.White),
                "white accumulator diverged from the scalar-only rebuild at " + context);
        assertArrayEquals(scalarRebuild(network, board, Piece.Black), incremental.currentAccumulator(Piece.Black),
                "black accumulator diverged from the scalar-only rebuild at " + context);
        // The score read from the incremental accumulators equals a fresh evaluator's and the from-scratch reference
        // with its own piece count and bucket, so a bucket taken from a parent position would show here.
        assertEquals(rebuildOracle.networkScore(board), incremental.networkScore(board),
                "network score diverged from a fresh evaluator at " + context);
        assertEquals(NnueReferenceScore.score(network, board), incremental.networkScore(board),
                "network score diverged from the independent reference at " + context);
    }

    /**
     * The bucket is a function of the current board, not of the parent: through make and unmake of a capture that
     * crosses a bucket boundary (30 to 29 pieces), an en passant capture (6 to 5), a capturing promotion (10 to 9)
     * and a null move, the score equals a fresh evaluator and the independent reference.
     */
    @ParameterizedTest(name = "{0}")
    @CsvSource({"SCRELU", "CRELU"})
    void bucketFollowsTheBoard(NnueNetwork.Activation activation) {
        NnueNetwork network = TestNetworks.syntheticV2(256, activation, 8);
        NnueEvaluator incremental = new NnueEvaluator(network);
        NnueEvaluator fresh = new NnueEvaluator(network);
        record Case(String label, String fen, int move, int piecesBefore, int piecesAfter) {}
        java.util.List<Case> cases = java.util.List.of(
                new Case("capture 30 to 29", "rnbqkbnr/1pp1pppp/8/3p4/4P3/8/1PPP1PPP/RNBQKBNR w KQkq - 0 2",
                        Move.of(36, 27), 30, 29),
                new Case("en passant 6 to 5", "4k3/p7/8/3pP3/8/8/P7/4K3 w - d6 0 1",
                        Move.of(28, 19, Move.FLAG_EN_PASSANT), 6, 5),
                new Case("capturing promotion 10 to 9", "1r2k3/P1p1p3/8/8/8/8/PPP5/4K2R w - - 0 1",
                        Move.of(8, 1, Move.FLAG_PROMO_R), 10, 9));
        for (Case c : cases) {
            Board board = new Board(c.fen());
            board.setSearchMode(true);
            incremental.reset(board);
            assertEquals(c.piecesBefore(), Long.bitCount(board.getAllOccupancy()), c.label());
            assertNotEquals(NnueNetwork.outputBucket(c.piecesBefore(), 8), NnueNetwork.outputBucket(c.piecesAfter(), 8),
                    c.label() + " must cross a bucket boundary");
            int before = incremental.networkScore(board);
            assertEquals(NnueReferenceScore.score(network, board), before, c.label() + " before");

            board.makeMove(c.move());
            incremental.onMake(board, c.move(), board.lastCapturedPiece());
            assertEquals(c.piecesAfter(), Long.bitCount(board.getAllOccupancy()), c.label());
            fresh.reset(board);
            assertEquals(fresh.networkScore(board), incremental.networkScore(board), c.label() + " after make");
            assertEquals(NnueReferenceScore.score(network, board), incremental.networkScore(board),
                    c.label() + " after make, independent reference");

            incremental.onUnmake();
            board.unmakeMove();
            assertEquals(before, incremental.networkScore(board), c.label() + " after unmake");
        }

        // Null move at 30 pieces: same bucket, other mover.
        Board board = new Board("rnbqkbnr/1pp1pppp/8/3p4/4P3/8/1PPP1PPP/RNBQKBNR w KQkq - 0 2");
        incremental.reset(board);
        int before = incremental.networkScore(board);
        incremental.onMakeNull();
        Board.NullMoveState state = board.makeNullMove();
        fresh.reset(board);
        assertEquals(fresh.networkScore(board), incremental.networkScore(board), "after null move");
        assertEquals(NnueReferenceScore.score(network, board), incremental.networkScore(board), "null move, reference");
        incremental.onUnmakeNull();
        board.unmakeNullMove(state);
        assertEquals(before, incremental.networkScore(board), "after unmake of the null move");
    }

    private static short[] scalarRebuild(NnueNetwork network, Board board, int perspectiveColor) {
        short[] acc = network.ftBiases().clone();
        short[] weights = network.ftWeights();
        FeatureExtractor.forEachPiece(board, (pieceColor, pieceType, square) ->
                NnueEvaluator.addFeatureScalar(acc,
                        FeatureExtractor.featureIndex(perspectiveColor, pieceColor, pieceType, square), weights));
        return acc;
    }
}
