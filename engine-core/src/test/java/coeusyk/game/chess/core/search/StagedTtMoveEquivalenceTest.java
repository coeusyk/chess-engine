package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Method;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The staged table move (a legal table move is searched before the other moves are generated) must leave the search
 * tree as it was. The trace hash folds ply, move index and move of every move the main search makes, so two runs with
 * the same hash searched the same moves in the same order with the same indices. The search results and node counts
 * are compared as well.
 */
class StagedTtMoveEquivalenceTest {

    private static final int[] NORMAL_WINDOW = {-50, 50};
    /** Every score is at or above beta, so the first move searched cuts. */
    private static final int[] CUTTING_WINDOW = {-30_999, -30_500};

    private static final String[] SEARCH_FENS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
            "r4rk1/3qppbp/6p1/2p1n3/2B1P3/2P5/P2Q1PPP/R4RK1 b - - 0 20",
            "4k3/8/8/8/8/8/4r3/4K3 w - - 0 1",
            "1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1",
    };

    @Test
    void fullSearchesVisitTheSameMovesWithTheSameIndices() {
        long stagedNodes = 0;
        for (String fen : SEARCH_FENS) {
            Run eager = search(fen, false);
            Run staged = search(fen, true);
            assertEquals(eager.traceHash, staged.traceHash, "move trace of " + fen);
            assertEquals(eager.result.nodesVisited(), staged.result.nodesVisited(), "nodes of " + fen);
            assertEquals(eager.result.quiescenceNodes(), staged.result.quiescenceNodes(), "qnodes of " + fen);
            assertEquals(eager.result.ttHits(), staged.result.ttHits(), "tt hits of " + fen);
            assertEquals(eager.result.scoreCp(), staged.result.scoreCp(), "score of " + fen);
            assertEquals(eager.result.principalVariation().size(), staged.result.principalVariation().size());
            assertEquals(String.valueOf(eager.result.bestMove().startSquare) + ">" + eager.result.bestMove().targetSquare,
                    String.valueOf(staged.result.bestMove().startSquare) + ">" + staged.result.bestMove().targetSquare,
                    "best move of " + fen);
            assertEquals(0, eager.stagedNodes, "the full path never stages");
            stagedNodes += staged.stagedNodes;
        }
        assertTrue(stagedNodes > 1_000, "the staged path must actually run, nodes staged: " + stagedNodes);
    }

    /** The staged path puts the table move first and sorts only the rest, so no other score may reach the table move's. */
    @Test
    void theTableMoveScoreExceedsEveryOtherPossibleScore() {
        assertTrue(MoveOrderer.TT_MOVE_BONUS > MoveOrderer.MAX_NON_TT_SCORE);
        assertTrue(MoveOrderer.TT_MOVE_BONUS > MoveOrderer.KILLER_1_BONUS);
        assertTrue(MoveOrderer.TT_MOVE_BONUS > QuietHistory.MAX);
    }

    /**
     * If the table move were ever missing from the generated moves, the staged node falls back to the generated moves
     * in full order behind it. The switch forces that branch at every completion; the search must finish and return a
     * legal move.
     */
    @Test
    void aCompletionThatMissesTheTableMoveStillFinishesWithALegalBestMove() {
        long misses = 0;
        for (String fen : SEARCH_FENS) {
            Searcher searcher = new Searcher();
            searcher.setStagedCompletionMissForTesting(true);
            searcher.setTranspositionTableSizeMb(1);
            Board board = board(fen);
            SearchResult result = searcher.searchDepth(board, 6);
            misses += searcher.stagedCompletionMissesForTesting();
            int[] legal = new int[256];
            int count = coeusyk.game.chess.core.movegen.MovesGenerator.generate(board, legal);
            int packed = result.bestMove().pack();
            boolean found = false;
            for (int i = 0; i < count; i++) {
                found |= legal[i] == packed;
            }
            assertTrue(found, "best move is legal in " + fen);
        }
        assertTrue(misses > 0, "the fallback branch must have run");
    }

    /** Ordering the rest after a table move in slot 0 equals the full ordering, moves and score vector alike. */
    @Test
    void orderingTheRestAfterTheTableMoveEqualsTheFullOrdering() {
        java.util.Random random = new java.util.Random(415);
        MoveOrderer orderer = new MoveOrderer();
        for (String fen : SEARCH_FENS) {
            Board board = board(fen);
            for (int step = 0; step < 40; step++) {
                int[] generated = new int[256];
                int count = coeusyk.game.chess.core.movegen.MovesGenerator.generate(board, generated);
                if (count == 0) {
                    break;
                }
                int[][] killers = new int[128][2];
                for (int[] row : killers) {
                    row[0] = generated[random.nextInt(count)];
                    row[1] = generated[random.nextInt(count)];
                }
                int[][] history = new int[QuietHistory.ROWS][QuietHistory.SQUARES];
                for (int[] row : history) {
                    for (int sq = 0; sq < row.length; sq++) {
                        row[sq] = random.nextInt(4) == 0 ? random.nextInt(2_001) - 1_000 : 0; // many ties
                    }
                }
                int tt = generated[random.nextInt(count)];

                int[] full = generated.clone();
                orderer.orderMoves(board, full, count, 3, tt, killers, history);
                int[] fullScores = orderer.scoringBufferForPly(3).clone();

                int[] staged = new int[256];
                int k = 0;
                while (generated[k] != tt) {
                    k++;
                }
                staged[0] = tt;
                System.arraycopy(generated, 0, staged, 1, k);
                System.arraycopy(generated, k + 1, staged, k + 1, count - k - 1);
                orderer.orderMovesAfterTtMove(board, staged, count, 3, killers, history);
                int[] stagedScores = orderer.scoringBufferForPly(3);

                for (int i = 0; i < count; i++) {
                    assertEquals(full[i], staged[i], fen + " step " + step + " move at " + i);
                    assertEquals(fullScores[i], stagedScores[i], fen + " step " + step + " score at " + i);
                }
                board.makeMove(generated[random.nextInt(count)]);
            }
        }
    }

    // ==================== A seeded table move at one node ====================

    private static final int KIWI_CASTLE_K = Move.of(60, 62, Move.FLAG_CASTLING_K);
    private static final String KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1";

    @Test
    void aLegalCastlingTableMoveIsSearchedFirstAndTheRestFollowsAsBefore() throws Exception {
        assertSeededSame(KIWIPETE, KIWI_CASTLE_K, true);
    }

    @Test
    void aLegalEnPassantTableMove() throws Exception {
        assertSeededSame("rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
                Move.of(28, 21, Move.FLAG_EN_PASSANT), true);
    }

    @Test
    void aLegalPromotionTableMove() throws Exception {
        assertSeededSame("1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1", Move.of(8, 0, Move.FLAG_PROMO_Q), true);
        assertSeededSame("1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1", Move.of(8, 1, Move.FLAG_PROMO_N), true);
    }

    @Test
    void aLegalCheckEvasionTableMove() throws Exception {
        assertSeededSame("4k3/8/8/8/8/8/4r3/4K3 w - - 0 1", Move.of(60, 52), true);
    }

    @Test
    void aLegalQuietAndCaptureTableMove() throws Exception {
        assertSeededSame(KIWIPETE, Move.of(45, 21), true); // Qf3xf6
        assertSeededSame(KIWIPETE, Move.of(48, 40), true); // a2-a3
    }

    @Test
    void anIllegalOrStaleTableMoveFallsBackToTheFullPath() throws Exception {
        // Castling through an attacked square.
        assertSeededSame("r3k2r/8/8/8/8/5q2/8/R3K2R w KQkq - 0 1", KIWI_CASTLE_K, false);
        // A pinned knight leaving the pin line.
        assertSeededSame("4k3/4r3/8/8/8/8/4N3/4K3 w - - 0 1", Move.of(52, 42), false);
        // A double push without its flag, a move from an empty square, a move of the other side.
        String start = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
        assertSeededSame(start, Move.of(52, 36), false);
        assertSeededSame(start, Move.of(36, 28), false);
        assertSeededSame(start, Move.of(12, 28, Move.FLAG_EP_TARGET), false);
        // The en passant flag with no en passant square, and a castle with the right gone.
        assertSeededSame(start, Move.of(52, 44, Move.FLAG_EN_PASSANT), false);
        assertSeededSame("r3k2r/8/8/8/8/8/8/R3K1R1 w Qkq - 0 1", KIWI_CASTLE_K, false);
        // Kxe2 is illegal once the rook is defended by the second rook.
        assertSeededSame("4k3/8/8/8/8/8/3rr3/4K3 w - - 0 1", Move.of(60, 52), false);
    }

    /**
     * The only legal move is a capture. Before the fix of issue 415 a node with one move read a stale negative score
     * and pruned it. The staged node reads slot 0 for its first move too, so it is set explicitly.
     */
    @Test
    void aTableMoveThatIsTheOnlyLegalCaptureIsNotPrunedByAStaleScore() throws Exception {
        String threeLosingCaptures = "1r5k/8/8/8/8/p5pp/P5pp/K5nQ w - - 0 1";
        String onlyCapture = "7k/8/8/8/8/8/1r6/K7 w - - 0 1";
        int rxb2 = Move.of(56, 49);
        for (boolean staged : new boolean[] {false, true}) {
            Searcher searcher = new Searcher();
            searcher.setStagedTtMoveEnabledForTesting(staged);
            searcher.setInstrumentationEnabled(true);
            alphaBeta(searcher, board(threeLosingCaptures), 1, 1, -30_000, 30_000);
            TranspositionTable table = new TranspositionTable(1);
            Board board = board(onlyCapture);
            table.store(board.getZobristHash(), rxb2, 1, 0, TTBound.UPPER_BOUND);
            searcher.setSharedTranspositionTable(table);
            int score = alphaBeta(searcher, board, 2, 1, -300, -299);
            assertTrue(score >= -299, "staged=" + staged + ": the only legal move was not searched, got " + score);
        }
    }

    private static void assertSeededSame(String fen, int ttMove, boolean expectStaged) throws Exception {
        for (int[] window : new int[][] {NORMAL_WINDOW, CUTTING_WINDOW}) {
            for (int depth : new int[] {1, 5}) {
                Run eager = seededNode(fen, ttMove, window, false, depth);
                Run staged = seededNode(fen, ttMove, window, true, depth);
                String label = fen + " move " + Move.from(ttMove) + ">" + Move.to(ttMove) + " flag " + Move.flag(ttMove)
                        + " window " + window[0] + "," + window[1] + " depth " + depth;
                assertEquals(eager.score, staged.score, "score, " + label);
                assertEquals(eager.traceHash, staged.traceHash, "move order and indices, " + label);
                assertEquals(0, eager.stagedNodes);
                if (depth == 1) {
                    // Below the node there is only quiescence, so a staged node can only be the seeded one.
                    assertEquals(expectStaged ? 1 : 0, staged.stagedNodes, "staged path taken, " + label);
                }
            }
        }
    }

    private static Run seededNode(String fen, int ttMove, int[] window, boolean staged, int depth) throws Exception {
        // Null move pruning is off so that the cutting window reaches the move loop instead of returning beta.
        Searcher searcher = new Searcher(true, true, false);
        searcher.setStagedTtMoveEnabledForTesting(staged);
        searcher.setInstrumentationEnabled(true);
        Board board = board(fen);
        TranspositionTable table = new TranspositionTable(1);
        // Stored one ply deep, so the entry neither cuts the node nor starts a singularity search.
        table.store(board.getZobristHash(), ttMove, 1, 0, TTBound.UPPER_BOUND);
        searcher.setSharedTranspositionTable(table);
        int score = alphaBeta(searcher, board, depth, 0, window[0], window[1]);
        return new Run(null, score, searcher.moveTraceHashForTesting(), searcher.stagedTtMoveNodesForTesting());
    }

    private static Run search(String fen, boolean staged) {
        Searcher searcher = new Searcher();
        searcher.setStagedTtMoveEnabledForTesting(staged);
        searcher.setInstrumentationEnabled(true);
        searcher.setTranspositionTableSizeMb(1);
        SearchResult result = searcher.searchDepth(board(fen), 8);
        return new Run(result, result.scoreCp(), searcher.moveTraceHashForTesting(),
                searcher.stagedTtMoveNodesForTesting());
    }

    private static Board board(String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        return board;
    }

    private static int alphaBeta(Searcher searcher, Board board, int depth, int ply, int alpha, int beta)
            throws Exception {
        Method alphaBeta = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class,
                int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
        alphaBeta.setAccessible(true);
        return (int) alphaBeta.invoke(searcher, board, depth, ply, alpha, beta,
                (BooleanSupplier) () -> false, false, 0, 4, false);
    }

    private record Run(SearchResult result, int score, long traceHash, long stagedNodes) {
    }
}
