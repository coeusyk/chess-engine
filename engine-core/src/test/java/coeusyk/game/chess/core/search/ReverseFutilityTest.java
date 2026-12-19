package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.TestNetworks;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Reverse futility pruning contracts. The gate is exercised guard by guard, the stalemate case runs through the
 * same method alphaBeta calls, and a few whole searches show the pruning does not change mates or pawn endings.
 */
class ReverseFutilityTest {

    private static final int MATE_SCORE = 100_000;
    // Black to move. The rook on h8 pins the bishop on b8 to the king on a8, the queen on b6 covers a7 and b7:
    // no legal move, and not in check. Black still has non-pawn material.
    private static final String STALEMATE_WITH_MATERIAL = "kb5R/8/1Q6/8/8/8/8/4K3 b - - 0 1";
    // The same position with the rook moved off the 8th rank: the bishop is free, so a legal move exists.
    private static final String SAME_WITHOUT_STALEMATE = "kb6/8/1Q6/8/8/8/8/4K2R b - - 0 1";
    private static final String MIDDLEGAME = "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 2 3";
    private static final String QUEEN_UP = "rnb1kbnr/pppp1ppp/8/4p3/4P3/2N2N2/PPPP1PPP/R1BQKB1R b KQkq - 0 3";
    private static final String PAWN_ENDING = "8/5pk1/8/8/8/8/5PK1/8 w - - 0 1";
    private static final int WINNING = 900;

    private static boolean gate(Searcher s, Board b, int depth, int alpha, int beta, boolean pv, boolean check,
                                boolean singular, boolean improving, int eval) {
        return s.canApplyReverseFutility(b, depth, alpha, beta, pv, check, singular, improving, eval);
    }

    @Test
    void gateAppliesToAQuietNonPvNodeFarAboveBeta() {
        Board board = new Board(MIDDLEGAME);
        assertTrue(gate(new Searcher(), board, 3, -1, 0, false, false, false, false, WINNING));
    }

    @Test
    void gateRefusesEachExcludedNodeKind() {
        Searcher searcher = new Searcher();
        Board board = new Board(MIDDLEGAME);
        assertFalse(gate(searcher, board, 3, -1, 0, true, false, false, false, WINNING), "PV node");
        assertFalse(gate(searcher, board, 3, -1, 0, false, true, false, false, WINNING), "in check");
        assertFalse(gate(searcher, board, 3, -1, 0, false, false, true, false, WINNING), "singularity verification");
        assertFalse(gate(searcher, board, 0, -1, 0, false, false, false, false, WINNING), "depth 0");
        assertFalse(gate(searcher, board, 7, -1, 0, false, false, false, false, WINNING), "above the depth cap");
        assertFalse(gate(searcher, board, 3, MATE_SCORE - 50, MATE_SCORE - 49, false, false, false, false, WINNING),
                "mate-range window");
        assertFalse(gate(searcher, board, 3, -MATE_SCORE + 50, 0, false, false, false, false, WINNING),
                "mate-range alpha");
        assertFalse(gate(searcher, board, 3, -1, 0, false, false, false, false, MATE_SCORE - 10), "mate-range eval");
    }

    @Test
    void gateRefusesAPawnOnlySideToMove() {
        Board board = new Board(PAWN_ENDING);
        assertFalse(gate(new Searcher(), board, 3, -1, 0, false, false, false, false, WINNING));
    }

    @Test
    void marginShrinksByOnePlyWhenImproving() {
        Searcher searcher = new Searcher();
        Board board = new Board(MIDDLEGAME);
        int depth = 4;
        int beta = 100;
        int justEnough = beta + 80 * depth;
        assertTrue(gate(searcher, board, depth, -1, beta, false, false, false, false, justEnough));
        assertFalse(gate(searcher, board, depth, -1, beta, false, false, false, false, justEnough - 1));
        assertTrue(gate(searcher, board, depth, -1, beta, false, false, false, true, justEnough - 80));
        assertFalse(gate(searcher, board, depth, -1, beta, false, false, false, true, justEnough - 81));
    }

    private static Searcher networkSearcher() {
        Searcher network = new Searcher();
        network.setEvaluatorStrategy(new NnueEvaluator(TestNetworks.synthetic(32, 255, 64, 127)));
        return network;
    }

    @Test
    void atDepthsOneAndTwoTheNetworkPathNeedsSixtyThreeCentipawnsOfClearance() {
        Searcher network = networkSearcher();
        Board board = new Board(MIDDLEGAME);
        int beta = 100;
        for (int depth = 1; depth <= 2; depth++) {
            int noClearance = beta + 80 * depth;
            assertFalse(gate(network, board, depth, -1, beta, false, false, false, false, noClearance + 62), "d" + depth);
            assertTrue(gate(network, board, depth, -1, beta, false, false, false, false, noClearance + 63), "d" + depth);
        }
        // Depth 2 improving: the clearance is measured from the one-ply margin.
        assertFalse(gate(network, board, 2, -1, beta, false, false, false, true, beta + 80 + 62));
        assertTrue(gate(network, board, 2, -1, beta, false, false, false, true, beta + 80 + 63));
    }

    @Test
    void fromDepthThreeTheNetworkPathKeepsTheUsualBoundary() {
        Searcher network = networkSearcher();
        Board board = new Board(MIDDLEGAME);
        int beta = 100;
        for (int depth = 3; depth <= 6; depth++) {
            int noClearance = beta + 80 * depth;
            assertTrue(gate(network, board, depth, -1, beta, false, false, false, false, noClearance), "d" + depth);
            assertFalse(gate(network, board, depth, -1, beta, false, false, false, false, noClearance - 1), "d" + depth);
        }
    }

    @Test
    void classicalAndTheEndingsClassicalOwnsKeepTheUsualBoundaryAtShallowDepth() {
        int beta = 100;
        int noClearance = beta + 80;
        assertTrue(gate(new Searcher(), new Board(MIDDLEGAME), 1, -1, beta, false, false, false, false, noClearance));
        // King, bishop and knight against king, white to move: Classical scores it on the network path.
        Board kbnk = new Board("8/5N2/8/8/K3B3/8/5k2/8 w - - 0 1");
        assertTrue(gate(networkSearcher(), kbnk, 1, -1, beta, false, false, false, false, noClearance));
        assertFalse(gate(networkSearcher(), kbnk, 1, -1, beta, false, false, false, false, noClearance - 1));
    }

    @Test
    void aStalematedNodeIsNotReturnedAsAWinEvenWhenStaticallyFarAboveBeta() {
        Board board = new Board(STALEMATE_WITH_MATERIAL);
        Searcher searcher = new Searcher();
        assertEquals(0, MovesGenerator.generate(board, new int[256]), "fixture must have no legal move");
        assertFalse(board.isActiveColorInCheck(), "fixture must not be check");
        assertTrue(gate(searcher, board, 3, -1, 0, false, false, false, false, WINNING),
                "the gate alone says yes, so only the legal-move test can stop the cut");

        int score = searcher.reverseFutilityScore(board, 5, 3, -1, 0, false, false, false, false, WINNING);

        assertEquals(Searcher.NO_REVERSE_FUTILITY_CUT, score);
    }

    @Test
    void aNodeWithALegalMoveIsReturnedAsTheStaticEval() {
        Board board = new Board(SAME_WITHOUT_STALEMATE);
        Searcher searcher = new Searcher();
        assertTrue(MovesGenerator.generate(board, new int[256]) > 0);

        int score = searcher.reverseFutilityScore(board, 5, 3, -1, 0, false, false, false, false, WINNING);

        // The cut returns the static eval less the margin, which is what the gate justified (still at least beta).
        assertEquals(WINNING - 80 * 3, score);
        assertTrue(score >= 0, "never below beta");
    }

    @Test
    void gateRefusesATablebaseRangeWindow() {
        Board board = new Board(MIDDLEGAME);
        int tablebaseRange = 99_700;
        assertFalse(gate(new Searcher(), board, 3, -1, tablebaseRange, false, false, false, false, WINNING), "beta in tablebase range");
        assertFalse(gate(new Searcher(), board, 3, -tablebaseRange, 0, false, false, false, false, WINNING), "alpha in tablebase range");
    }

    @Test
    void gateRefusesANodeNearTheFiftyMoveHorizon() {
        Searcher searcher = new Searcher();
        assertTrue(gate(searcher, new Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 10 3"),
                3, -1, 0, false, false, false, false, WINNING));
        assertFalse(gate(searcher, new Board("r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 90 3"),
                3, -1, 0, false, false, false, false, WINNING), "clock 90 plus depth 3 plus the extension allowance reaches 100");
    }

    @Test
    void improvingDoesNotRemoveTheMarginAtDepthOne() {
        Searcher searcher = new Searcher();
        Board board = new Board(MIDDLEGAME);
        assertFalse(gate(searcher, board, 1, -1, 100, false, false, false, true, 100 + 79), "one margin still applies at depth 1");
        assertTrue(gate(searcher, board, 1, -1, 100, false, false, false, true, 100 + 80));
    }

    @Test
    void disablingTheFeatureNeverCuts() {
        Board board = new Board(SAME_WITHOUT_STALEMATE);
        Searcher searcher = new Searcher();
        searcher.setReverseFutilityEnabledForTesting(false);

        assertEquals(Searcher.NO_REVERSE_FUTILITY_CUT,
                searcher.reverseFutilityScore(board, 5, 3, -1, 0, false, false, false, false, WINNING));
    }

    @Test
    void mateInOneIsFoundWithAndWithoutThePruning() {
        for (String fen : new String[] {
                "6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1",
                "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K2R w KQkq - 4 4"}) {
            SearchResult on = search(fen, 6, true);
            SearchResult off = search(fen, 6, false);

            assertNotNull(on.bestMove());
            assertEquals(off.bestMove().startSquare, on.bestMove().startSquare, fen);
            assertEquals(off.bestMove().targetSquare, on.bestMove().targetSquare, fen);
            assertEquals(off.scoreCp(), on.scoreCp(), fen);
            assertTrue(on.scoreCp() >= MATE_SCORE - 10, "mate score kept: " + on.scoreCp());
        }
    }

    @Test
    void aPawnEndingSearchesIdenticallyWithAndWithoutThePruning() {
        SearchResult on = search(PAWN_ENDING, 9, true);
        SearchResult off = search(PAWN_ENDING, 9, false);

        assertEquals(off.nodesVisited(), on.nodesVisited(), "no side has non-pawn material, so nothing may be cut");
        assertEquals(off.scoreCp(), on.scoreCp());
    }

    @Test
    void aWinningMaterialPositionVisitsFewerNodesWithThePruning() {
        SearchResult on = search(QUEEN_UP, 7, true);
        SearchResult off = search(QUEEN_UP, 7, false);

        assertTrue(on.nodesVisited() < off.nodesVisited(),
                "on=" + on.nodesVisited() + " off=" + off.nodesVisited());
    }

    private static SearchResult search(String fen, int depth, boolean pruning) {
        Searcher searcher = new Searcher();
        searcher.setReverseFutilityEnabledForTesting(pruning);
        return searcher.searchDepth(new Board(fen), depth);
    }
}
