package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.notation.SanConverter;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Characterization for #287 (Invariant initiative #399). This test documents what the search does today. It is
 * not a fix and it is not a specification. If a later change to the table or the search makes an assertion fail,
 * that is the signal to re-read the #287 record, not necessarily a regression.
 *
 * <p>Background. The transposition-table key has no repetition history. {@code Board.isRepetitionDraw()} returns
 * a draw for a third occurrence counting positions before the search root (the game history, identical on every
 * path of one search) and for a second occurrence at or after the root (an in-tree two-fold, path dependent).
 * Mate-range cutoffs are rejected since PR #337 (commit 03b4d43, which cites this issue). {@code Searcher}
 * records the game-history form as an accepted graph-history effect (comment above {@code ttScoreUsable} in
 * {@code alphaBeta}: the table lives for one game and is cleared on ucinewgame).
 *
 * <p>Three kinds of case, in order of how close they are to normal play:
 * <ol>
 *   <li>{@link #inTreeTranspositionReturnsAPathInconsistentScoreUnsearched()}: one search root, one table, the
 *       same position reached by two move orders. One order makes a descendant an in-tree two-fold and the other
 *       does not, with no game history at all. This is the form that can occur inside one search.</li>
 *   <li>{@link #shorterHistoryEntryIsReturnedWhenTheDescendantHasBecomeAThirdOccurrence()}: an entry stored under
 *       a shorter game history is probed after the game history has grown, so that a descendant is now a third
 *       occurrence. Within one game repetition counts only grow, so this is the direction a game can produce.</li>
 *   <li>The nested {@code ConstructedHistoryFreeProbe} tests: an entry stored with the game history is probed on a
 *       board with the same FEN and an empty history. Normal UCI play does not produce this state (the history
 *       before the root is the same on every path of a search and only grows between searches). It is kept as the
 *       direct form of the plan in the #287 comment of 2026-12-04, and as the tool that located the positions.</li>
 * </ol>
 *
 * <p>Method. {@code alphaBeta} is called by reflection on a cleared 1 MB table and a fresh {@link Searcher}
 * (default flags, contempt 0, classical evaluator, check-extension allowance 4), so no iterative deepening,
 * aspiration window, warm killer or history table is involved and the result does not depend on move ordering.
 * The call is made at the matching ply, and at ply 0 where the root is the position itself. A ply 0 call stands
 * in for an interior node: {@code searchRoot} reads the table only for a move hint (Searcher.java line 1011)
 * and never takes a cutoff, whereas {@code alphaBeta} takes one at any ply and for any window type, since
 * {@code applyTtBound} has no ply or PV condition. {@code ttHits == 1} with {@code nodes == 0} is the evidence
 * that the stored score was returned and nothing was searched. The scores 0 asserted for the draws hold at
 * contempt 0 only (the contempt value is added at a draw node when the side to move is ahead or behind). No
 * score in these cases is in the mate range.
 *
 * <p>In the search and the evaluator the only reader of the zobrist history is {@code Board.isRepetitionDraw()}
 * (called from {@code alphaBeta} and from {@code quiescence} at qPly above 0), so two searches of one FEN differ
 * through the history only by it. {@code Board.isThreefoldRepetition()} has no search caller.
 *
 * <p>Plan step 4 deviation. The plan compares each stored entry with a cold no-history search of that node at the
 * entry's depth. That comparison flags differences unrelated to the history. In game A with the root at ply 122
 * and depth 8, the stored entry two plies down is -1056, while a cold no-history search of that node gives -2006
 * and a cold search with the path history also gives -2006. The walk therefore compares the history table with
 * the table of a no-history search of the same root, which isolates the history because the search is
 * deterministic.
 *
 * <p>Assertions are split by what they depend on. The tests directly in this class assert the table mechanics
 * (reuse is unsearched and differs from the cold result, and the controls) and hold for any search shape. The
 * nested {@code SearchShapeDependent} class pins things that a search or evaluation tweak can change (which entry
 * an ancestor search leaves, how far a principal path diverges), so that a change there cannot mask the core
 * result and a failure there is informative about shape and not about the mechanism.
 *
 * <p>Fixtures. A is the last plies of game 2500_black of the 2026-11-27 manual games (the game of
 * {@code MateTtRepetitionRegressionTest}, plies 106 to 125). C is game 1600_black (plies 46 to 56). The rook
 * shuffle S and the in-tree fixture are hand-made. {@link #scanArchivedGames()} found the game positions.
 */
class TtRepetitionHistoryReuseCharacterizationTest {

    private static final int WIDE = 90_000; // inside the non-mate range, so an EXACT entry is cut regardless of the window
    private static final int MATE_RANGE_MIN = 100_000 - 128;

    private static final String START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

    // Game 2500_black, anchored at ply 106 (the last irreversible move). White (the side with the king and one
    // pawn) shuffles Kg3-h2-g3 against two bishops; at ply 124 Kh2 would be the third occurrence.
    private static final String GAME_A_ANCHOR = "8/5p2/2b2k2/7p/3b3P/6K1/8/8 w - - 0 54";
    private static final List<String> GAME_A_MOVES = List.of(
            "g3f4", "f6e6", "f4g3", "e6f6", "g3f4", "f6e6", "f4g3", "d4e3", "g3h3", "e6f6", "h3h2", "f6g7",
            "h2g3", "g7f6", "g3h2", "f6g7", "h2g3", "g7f6");

    // Game 1600_black, anchored at ply 46: a knight cycle (Ne4-f2-e4, Kg3-h3-g3) before ply 56.
    private static final String GAME_C_ANCHOR = "r1br2k1/pp5p/8/5pp1/7n/P2nP1K1/1P1PN2P/R1B4R w - g6 0 24";
    private static final List<String> GAME_C_MOVES = List.of(
            "e2f4", "d3c5", "h1g1", "c5e4", "g3h3", "e4f2", "h3g3", "f2e4", "g3h3", "h4f3");

    // Hand-made: Black is a rook down and shuffles Kg8-h7-g8 against Rd1-d2-d1 (luft on h7, so no back-rank mate).
    // The position after the last move is 8/5ppk/7p/8/8/8/5PPP/3R2K1 b - - 7 4.
    private static final String SHUFFLE_ANCHOR = "6k1/5pp1/7p/8/8/8/5PPP/3R2K1 w - - 0 1";
    private static final List<String> SHUFFLE_MOVES = List.of("d1d2", "g8h7", "d2d1", "h7g8", "d1d2", "g8h7", "d2d1");

    // Hand-made in-tree fixture. White (one rook against two) has the moves A = a2a3 (irreversible), B = Kg1-h1 and
    // Black has c = Kg8-h7 and c' = Kh7-g8. Both orders below reach the same position X (White to move, ply 4):
    // 2r1r1k1/5pp1/7p/8/8/P7/5PPP/3R3K w. In REPEATING_ORDER the move Kh1-g1 from X returns to the position after
    // a2a3 (ply 1), an in-tree two-fold, so it draws. In CLEAN_ORDER a2a3 is played after the king move, which
    // puts the position after Kg1-h1 (ply 1) outside the reversible window, and no descendant of X repeats.
    private static final String IN_TREE_ROOT = "2r1r1k1/5pp1/7p/8/8/8/P4PPP/3R2K1 w - - 0 1";
    private static final List<String> REPEATING_ORDER = List.of("a2a3", "g8h7", "g1h1", "h7g8");
    private static final List<String> CLEAN_ORDER = List.of("g1h1", "g8h7", "a2a3", "h7g8");
    private static final int IN_TREE_PLY = 4;

    /** One run of alphaBeta: the score and the two counters that show whether anything was searched. */
    private record Run(int score, long ttHits, long nodes) {
    }

    private static Move legal(Board board, String uci) {
        int from = (8 - (uci.charAt(1) - '0')) * 8 + uci.charAt(0) - 'a';
        int to = (8 - (uci.charAt(3) - '0')) * 8 + uci.charAt(2) - 'a';
        return new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                .filter(m -> m.startSquare == from && m.targetSquare == to)
                .findFirst()
                .orElseThrow(() -> new AssertionError("illegal move " + uci));
    }

    private static Board withHistory(String anchorFen, List<String> moves) {
        Board board = new Board(anchorFen);
        for (String move : moves) {
            board.makeMove(legal(board, move));
        }
        return board;
    }

    /** The same position with no game history: same FEN, so same clock, castling and en passant, empty zobrist stack. */
    private static Board withoutHistory(Board board) {
        return new Board(board.toFen());
    }

    /** A board whose search root is the FEN, with the moves then made inside the search (root marked first). */
    private static Board inTreePath(String rootFen, List<String> moves) {
        Board board = new Board(rootFen);
        board.setSearchMode(true);
        board.markSearchRoot();
        for (String move : moves) {
            board.makeMove(legal(board, move));
        }
        return board;
    }

    /** Search with the board's current position as the root, so the board's moves so far are the game history. */
    private static Run search(TranspositionTable table, Board board, int depth, int alpha, int beta) throws Exception {
        board.setSearchMode(true);
        board.markSearchRoot();
        return searchAtPly(table, board, depth, 0, alpha, beta);
    }

    /** alphaBeta at the given ply on a board whose search root the caller has already marked. */
    private static Run searchAtPly(TranspositionTable table, Board board, int depth, int ply, int alpha, int beta)
            throws Exception {
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(table);
        Method alphaBeta = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class,
                int.class, int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
        alphaBeta.setAccessible(true);
        int score = (int) alphaBeta.invoke(searcher, board, depth, ply, alpha, beta, (BooleanSupplier) () -> false,
                false, 0, 4, false);
        return new Run(score, counter(searcher, "ttHits"), counter(searcher, "nodesVisited"));
    }

    private static long counter(Searcher searcher, String field) throws Exception {
        var f = Searcher.class.getDeclaredField(field);
        f.setAccessible(true);
        return f.getLong(searcher);
    }

    /** Bound, depth, score and best move of the entry stored for the board's position, or MISS. */
    private static String entry(TranspositionTable table, Board board) {
        long data = table.probeData(board.getZobristHash());
        if (data == TranspositionTable.MISS) {
            return "MISS";
        }
        int best = TranspositionTable.bestMoveOf(data);
        String move = "none";
        for (Move m : new MovesGenerator(board).getActiveMoves(board.getActiveColor())) {
            if (m.pack() == best) {
                move = SanConverter.toUci(m);
            }
        }
        return TranspositionTable.boundOf(data) + " d=" + TranspositionTable.depthOf(data)
                + " s=" + TranspositionTable.scoreOf(data) + " mv=" + move;
    }

    private static int storedScore(TranspositionTable table, Board board) {
        return TranspositionTable.scoreOf(table.probeData(board.getZobristHash()));
    }

    /** A search to run against a table; each call builds its own board so no state is shared between calls. */
    private interface Call {
        Run on(TranspositionTable table) throws Exception;
    }

    /**
     * Store with one path, probe with another, against one table, with the controls: the probe on a fresh table
     * and on the same table cleared (both must be the cold result), the probe on a table warmed by the probe path
     * itself (a hit on its own entry), and the store run again on a fresh table (determinism).
     */
    private record CrossPath(Run store, String storedEntry, int storedScore, Run probe, Run coldProbe,
                             Run clearedControl, Run warmOwnPathControl, Run storeAgain) {
    }

    private static CrossPath crossPath(Call store, Board storedPosition, Call probe) throws Exception {
        TranspositionTable table = new TranspositionTable(1);
        Run stored = store.on(table);
        String storedEntry = entry(table, storedPosition);
        int storedScore = storedScore(table, storedPosition);
        Run reuse = probe.on(table);
        Run cold = probe.on(new TranspositionTable(1));
        table.clear();
        Run cleared = probe.on(table);
        TranspositionTable warm = new TranspositionTable(1);
        probe.on(warm);
        Run warmReuse = probe.on(warm);
        Run again = store.on(new TranspositionTable(1));
        return new CrossPath(stored, storedEntry, storedScore, reuse, cold, cleared, warmReuse, again);
    }

    private static void assertPathInconsistentReuse(CrossPath c, String message) {
        assertEquals(c.storedScore(), c.probe().score(), message + ": the probe returns the stored score");
        assertEquals(1, c.probe().ttHits(), message + ": one table hit");
        assertEquals(0, c.probe().nodes(), message + ": no node searched, so no move ordering involved");
        assertNotEquals(c.storedScore(), c.coldProbe().score(),
                message + ": a cold search on the probe path returns something else");
        // Controls.
        assertEquals(c.coldProbe(), c.clearedControl(),
                message + ": on a cleared table the call returns the cold result");
        // ttHits can be above 0 for the cold run: it counts interior transpositions during the search.
        assertTrue(c.clearedControl().nodes() > 0, message + ": the cleared table forces a search");
        assertEquals(c.coldProbe().score(), c.warmOwnPathControl().score(),
                message + ": reuse of an entry stored by the probe path itself gives the cold score");
        assertEquals(1, c.warmOwnPathControl().ttHits(), message + ": the warm control hit the table too");
        assertEquals(0, c.warmOwnPathControl().nodes(), message + ": the warm control searched nothing");
        assertEquals(c.store(), c.storeAgain(), message + ": the storing search is deterministic");
        assertTrue(Math.abs(c.storedScore()) < MATE_RANGE_MIN && Math.abs(c.coldProbe().score()) < MATE_RANGE_MIN,
                message + ": outside the mate range, where PR #337 already rejects table cutoffs");
    }

    /**
     * The in-tree form, in one search and with no game history. Root {@link #IN_TREE_ROOT}, one table, the same
     * position X at ply 4 reached by two move orders. Through {@link #REPEATING_ORDER} the move Kh1-g1 from X is an
     * in-tree two-fold, so X stores the draw. Through {@link #CLEAN_ORDER} it is not, and X is lost by about 600.
     * Observed (depth: repeating order, clean order): 3: 0, -588; 4: 0, -630; 6: 0, -582. Both directions are
     * returned unsearched to the other order (hit 1, nodes 0): the draw to the clean order, and the clean score to
     * the repeating order. The halfmove clock differs between the orders (3 and 1) and is part of the repetition
     * window itself, not a separate input.
     */
    @Test
    void inTreeTranspositionReturnsAPathInconsistentScoreUnsearched() throws Exception {
        assertEquals(inTreePath(IN_TREE_ROOT, REPEATING_ORDER).getZobristHash(),
                inTreePath(IN_TREE_ROOT, CLEAN_ORDER).getZobristHash(), "both orders reach one position");
        for (int depth : new int[]{3, 4, 6}) {
            Call repeating = t -> searchAtPly(t, inTreePath(IN_TREE_ROOT, REPEATING_ORDER), depth, IN_TREE_PLY, -WIDE, WIDE);
            Call clean = t -> searchAtPly(t, inTreePath(IN_TREE_ROOT, CLEAN_ORDER), depth, IN_TREE_PLY, -WIDE, WIDE);
            Board x = inTreePath(IN_TREE_ROOT, REPEATING_ORDER);

            CrossPath drawToClean = crossPath(repeating, x, clean);
            String message = "store via repeating order, probe via clean order, depth " + depth;
            assertEquals(0, drawToClean.store().score(), message + ": the two-fold is a draw");
            assertTrue(drawToClean.storedEntry().startsWith("EXACT d=" + depth + " s=0 "), drawToClean.storedEntry());
            assertTrue(drawToClean.coldProbe().score() < -300, message + ": lost without the draw");
            assertPathInconsistentReuse(drawToClean, message);

            CrossPath cleanToDraw = crossPath(clean, x, repeating);
            message = "store via clean order, probe via repeating order, depth " + depth;
            assertTrue(cleanToDraw.storedScore() < -300, message);
            assertEquals(0, cleanToDraw.coldProbe().score(), message + ": a cold search of this order finds the draw");
            assertPathInconsistentReuse(cleanToDraw, message);
        }
    }

    /**
     * The direction a game can produce: the entry is stored under a shorter game history and probed after the history
     * has grown. Same position (same hash) at the end of both histories, and a descendant that is not a third
     * occurrence under the shorter history and is one under the longer. Game A: the shorter history is the first 14
     * moves (ply 120), the longer all 18 (ply 124). Observed (depth: stored with the shorter history, cold with the
     * longer): 4: -1009, 0; 6: -1046, 0; 8: -1076, 0. Shuffle S: the first 3 moves against all 7. Observed: 4: -605, 0;
     * 6: -624, 0; 8: -640, 0. The longer-history probe returns the stale score unsearched.
     */
    @Test
    void shorterHistoryEntryIsReturnedWhenTheDescendantHasBecomeAThirdOccurrence() throws Exception {
        Object[][] fixtures = {
                {"game A ply 120 to 124", GAME_A_ANCHOR, GAME_A_MOVES, 14},
                {"shuffle S ply 3 to 7", SHUFFLE_ANCHOR, SHUFFLE_MOVES, 3},
        };
        for (Object[] fixture : fixtures) {
            @SuppressWarnings("unchecked")
            List<String> moves = (List<String>) fixture[2];
            String anchor = (String) fixture[1];
            int shorter = (Integer) fixture[3];
            assertEquals(withHistory(anchor, moves.subList(0, shorter)).getZobristHash(),
                    withHistory(anchor, moves).getZobristHash(), fixture[0] + ": one position under both histories");
            for (int depth : new int[]{4, 6, 8}) {
                Call stale = t -> search(t, withHistory(anchor, moves.subList(0, shorter)), depth, -WIDE, WIDE);
                Call grown = t -> search(t, withHistory(anchor, moves), depth, -WIDE, WIDE);
                CrossPath c = crossPath(stale, withHistory(anchor, moves), grown);
                String message = fixture[0] + " depth " + depth;
                assertTrue(c.storedEntry().startsWith("EXACT d=" + depth + " "), message + ": " + c.storedEntry());
                assertTrue(c.storedScore() < -500, message + ": the shorter history sees no draw");
                assertEquals(0, c.coldProbe().score(), message + ": the third occurrence is a draw under the longer history");
                assertPathInconsistentReuse(c, message);
            }
        }
    }

    /**
     * The constructed form: an entry stored with the game history, probed on a board with the same FEN and no history.
     * Normal UCI play does not produce this state, because the history before the root is the same on every path of
     * one search and only grows between searches. It is the direct form of the 2026-12-04 plan and it located the
     * positions above. The no-history board is built from the FEN, so clock, castling rights and en passant square
     * match and the zobrist stack is the only difference.
     */
    @Nested
    class ConstructedHistoryFreeProbe {

        /**
         * Steps 2 and 3 of the #287 plan on one position and one window: the history search fills the table, the
         * no-history search then runs on that same table, with the controls of {@link CrossPath}.
         */
        private CrossPath reproduce(String anchor, List<String> moves, int depth, int alpha, int beta) throws Exception {
            Call withHistory = t -> search(t, TtRepetitionHistoryReuseCharacterizationTest.withHistory(anchor, moves), depth, alpha, beta);
            Call without = t -> search(t, withoutHistory(TtRepetitionHistoryReuseCharacterizationTest.withHistory(anchor, moves)),
                    depth, alpha, beta);
            return crossPath(withHistory, TtRepetitionHistoryReuseCharacterizationTest.withHistory(anchor, moves), without);
        }

        /**
         * Game 2500_black ply 124, White to move. With the game history Kg3-h2 is the third occurrence of a position,
         * so the position scores 0 although White is two bishops down. Without the history it scores about -1000.
         * Observed (depth: with history, cold without): 4: 0, -1009; 6: 0, -1046; 8: 0, -1076.
         */
        @Test
        void gameAPly124RepetitionScoreIsReusedWithoutTheHistory() throws Exception {
            for (int depth : new int[]{4, 6, 8}) {
                CrossPath c = reproduce(GAME_A_ANCHOR, GAME_A_MOVES, depth, -WIDE, WIDE);
                String message = "game A ply 124 depth " + depth;
                assertEquals(0, c.store().score(), message + ": the third occurrence is a draw");
                assertTrue(c.storedEntry().startsWith("EXACT d=" + depth + " s=0 "), message + ": " + c.storedEntry());
                assertTrue(c.coldProbe().score() < -500, message + ": the position is lost without the draw");
                assertPathInconsistentReuse(c, message);
            }
        }

        /** The same position in a window where the stored entry is a lower bound: 0 is at or above beta, so it cuts. */
        @Test
        void gameAPly124LowerBoundFromTheRepetitionCutsWithoutTheHistory() throws Exception {
            CrossPath c = reproduce(GAME_A_ANCHOR, GAME_A_MOVES, 6, -200, -100);
            assertTrue(c.storedEntry().startsWith("LOWER_BOUND d=6 s=0"), c.storedEntry());
            assertEquals(0, c.store().score());
            assertEquals(new Run(0, 1, 0), c.probe());
            assertTrue(c.coldProbe().score() < -100, "cold, the position fails low: " + c.coldProbe());
            assertEquals(c.coldProbe(), c.clearedControl());
        }

        /** Control: a window in which the stored bound does not apply returns the same score with and without the history. */
        @Test
        void gameAPly124WindowAboveBothScoresShowsNoDifference() throws Exception {
            CrossPath c = reproduce(GAME_A_ANCHOR, GAME_A_MOVES, 6, 100, 200);
            assertTrue(c.storedEntry().startsWith("UPPER_BOUND d=6"), c.storedEntry());
            assertEquals(c.coldProbe().score(), c.probe().score(),
                    "both fail low at alpha, so the history is not visible in this window");
        }

        /** Hand-made shuffle: Black, a rook down, completes the third occurrence. Observed: 4: 0, -605; 6: 0, -624. */
        @Test
        void rookShuffleRepetitionScoreIsReusedWithoutTheHistory() throws Exception {
            for (int depth : new int[]{4, 6}) {
                CrossPath c = reproduce(SHUFFLE_ANCHOR, SHUFFLE_MOVES, depth, -WIDE, WIDE);
                String message = "shuffle depth " + depth;
                assertEquals(0, c.store().score(), message);
                assertTrue(c.coldProbe().score() < -500, message);
                assertPathInconsistentReuse(c, message);
            }
        }
    }

    /**
     * Assertions that depend on the search shape (which entries a search leaves, how a principal path diverges, which
     * depth first shows a difference) and on the evaluator. A search or evaluation change can legitimately move these
     * without touching the mechanism asserted above.
     */
    @Nested
    class SearchShapeDependent {

        /**
         * Cases where the repetition is not the root's immediate choice. Game A ply 125 (the position after the third
         * occurrence) at depth 8: 1058 with the history, 1069 without. Game 1600_black ply 56 at depth 8: -821 with,
         * -797 without. For these two the history dependence is established (the history is the only differing input)
         * but the draw inside the tree is not instrumented, so the mechanism is inferred and not observed.
         */
        @Test
        void smallerHistoryDependentScoresAreAlsoReusedWithoutTheHistory() throws Exception {
            List<String> ply125 = new ArrayList<>(GAME_A_MOVES);
            ply125.add("g3h2");
            for (Object[] fixture : new Object[][]{{"game A ply 125 depth 8", GAME_A_ANCHOR, ply125},
                    {"game C ply 56 depth 8", GAME_C_ANCHOR, GAME_C_MOVES}}) {
                String anchor = (String) fixture[1];
                @SuppressWarnings("unchecked")
                List<String> moves = (List<String>) fixture[2];
                Call with = t -> search(t, withHistory(anchor, moves), 8, -WIDE, WIDE);
                Call without = t -> search(t, withoutHistory(withHistory(anchor, moves)), 8, -WIDE, WIDE);
                CrossPath c = crossPath(with, withHistory(anchor, moves), without);
                assertNotEquals(c.store().score(), c.coldProbe().score(), (String) fixture[0]);
                assertPathInconsistentReuse(c, (String) fixture[0]);
            }
        }

        /**
         * Step 4: walk the principal path stored by a history search and compare each entry with the entry the same
         * root stores without history. Returns the indexes (0 is the root) of the nodes whose entries differ.
         */
        private List<Integer> divergentPathNodes(String anchor, List<String> moves, int depth, int[] rootScores)
                throws Exception {
            TranspositionTable withTable = new TranspositionTable(1);
            TranspositionTable withoutTable = new TranspositionTable(1);
            Board root = withHistory(anchor, moves);
            rootScores[0] = search(withTable, root, depth, -WIDE, WIDE).score();
            rootScores[1] = search(withoutTable, withoutHistory(root), depth, -WIDE, WIDE).score();
            List<String> path = new ArrayList<>(moves);
            List<Integer> divergent = new ArrayList<>();
            for (int i = 0; i < depth + 2; i++) {
                Board node = withHistory(anchor, path);
                String withEntry = entry(withTable, node);
                if (withEntry.equals("MISS")) {
                    break;
                }
                if (!withEntry.equals(entry(withoutTable, withoutHistory(node)))) {
                    divergent.add(i);
                }
                String best = withEntry.substring(withEntry.indexOf("mv=") + 3);
                if (best.equals("none")) {
                    break;
                }
                path.add(best);
            }
            return divergent;
        }

        /**
         * From roots 1 to 4 plies above the repeated position, the root score and every entry on the principal path
         * are identical with and without the history, at depth 6 and 8 in game A and depth 6 in the shuffle. The side
         * that is ahead can leave the line before the repetition, so the repeated score is not selected by the
         * ancestors here. Contrast with the root at the repeated position, where the root entry itself differs.
         */
        @Test
        void ancestorsAboveTheRepeatedPositionAreNotAffectedOnThesePositions() throws Exception {
            int[] scores = new int[2];
            for (int cut = GAME_A_MOVES.size() - 1; cut >= GAME_A_MOVES.size() - 4; cut--) {
                for (int depth : new int[]{6, 8}) {
                    List<Integer> divergent = divergentPathNodes(GAME_A_ANCHOR, GAME_A_MOVES.subList(0, cut), depth, scores);
                    String message = "game A ply " + (106 + cut) + " depth " + depth;
                    assertEquals(scores[0], scores[1], message + ": root score");
                    assertEquals(List.of(), divergent, message + ": path entries");
                }
            }
            for (int cut = SHUFFLE_MOVES.size() - 1; cut >= SHUFFLE_MOVES.size() - 3; cut--) {
                List<Integer> divergent = divergentPathNodes(SHUFFLE_ANCHOR, SHUFFLE_MOVES.subList(0, cut), 6, scores);
                assertEquals(scores[0], scores[1], "shuffle cut " + cut + ": root score");
                assertEquals(List.of(), divergent, "shuffle cut " + cut + ": path entries");
            }
            // At the repeated position itself the root entry differs.
            List<Integer> atRoot = divergentPathNodes(GAME_A_ANCHOR, GAME_A_MOVES, 6, scores);
            assertEquals(0, scores[0]);
            assertTrue(scores[1] < -500);
            assertEquals(List.of(0), atRoot);
        }

        /**
         * An ordinary search from an ancestor does store a history-derived entry for the repeated position, off the
         * principal path, as a lower bound. A root at game A ply 121 (three plies above ply 124), depth 8, leaves
         * LOWER_BOUND depth 3 score 0 at the ply 124 position (depth 6 leaves depth 1, score 0). A no-history probe at
         * depth 3 in a window whose beta is below 0 is cut by that bound and returns 0 with one hit and no node, where a
         * cold no-history search fails low. The ancestor's own root score is the same with and without the history.
         */
        @Test
        void ancestorSearchStoresARepetitionLowerBoundAtTheRepeatedPosition() throws Exception {
            Board x = withHistory(GAME_A_ANCHOR, GAME_A_MOVES);
            TranspositionTable table = new TranspositionTable(1);
            search(table, withHistory(GAME_A_ANCHOR, GAME_A_MOVES.subList(0, GAME_A_MOVES.size() - 3)), 8, -WIDE, WIDE);
            assertTrue(entry(table, x).startsWith("LOWER_BOUND d=3 s=0"), entry(table, x));

            Run reuse = search(table, withoutHistory(x), 3, -200, -100);
            Run cold = search(new TranspositionTable(1), withoutHistory(x), 3, -200, -100);
            assertEquals(new Run(0, 1, 0), reuse);
            assertTrue(cold.score() < -100, "cold, fails low: " + cold);
            assertTrue(cold.nodes() > 0);
        }

        /**
         * Game C ply 56 is the only case here where the divergence runs down the whole stored path: every node of the
         * with-history path differs from the no-history entry (about 24 cp, 821 against 797), and below ply 5 the
         * no-history table holds no entry or a bound where the history table holds an exact one. The path does not
         * localize an entry point, because the two searches choose different lines.
         */
        @Test
        void gameCPly56DivergesAlongTheWholePath() throws Exception {
            int[] scores = new int[2];
            List<Integer> divergent = divergentPathNodes(GAME_C_ANCHOR, GAME_C_MOVES, 8, scores);
            assertNotEquals(scores[0], scores[1]);
            assertEquals(List.of(0, 1, 2, 3, 4, 5, 6, 7, 8), divergent);
        }
    }

    /**
     * Step 1 driver: for every position of the eight archived manual games whose halfmove clock is at least 4
     * (so a four-ply cycle can exist), compare the cold score at the given depth with the game history on the
     * board and without it, and print the positions where the two differ. Off by default because it searches about
     * 280 times per depth. Run with {@code -Dvex.ttRepScan=true -Dtest=TtRepetitionHistoryReuseCharacterizationTest#scanArchivedGames}
     * and the environment variable {@code VEX_TT_REP_SCAN_DEPTH} (default 6).
     */
    @Test
    @EnabledIfSystemProperty(named = "vex.ttRepScan", matches = "true")
    void scanArchivedGames() throws Exception {
        int depth = Integer.parseInt(System.getenv().getOrDefault("VEX_TT_REP_SCAN_DEPTH", "6"));
        Path games = Path.of("../docs/engineering/investigations/2026-11-27-manual-games/games");
        List<Path> files = new ArrayList<>();
        try (var stream = Files.newDirectoryStream(games, "*.pgn")) {
            stream.forEach(files::add);
        }
        files.sort(null);
        int scanned = 0;
        for (Path file : files) {
            List<String> moves = pgnMoves(file);
            Board running = new Board();
            for (int ply = 1; ply <= moves.size(); ply++) {
                running.makeMove(legal(running, moves.get(ply - 1)));
                if (running.getHalfmoveClock() < 4 || running.isCheckmate()) {
                    continue;
                }
                scanned++;
                Board history = withHistory(START, moves.subList(0, ply));
                int with = search(new TranspositionTable(1), history, depth, -WIDE, WIDE).score();
                int without = search(new TranspositionTable(1), withoutHistory(history), depth, -WIDE, WIDE).score();
                if (with != without) {
                    System.out.println("TT-REP-SCAN " + file.getFileName() + " ply " + ply + " depth " + depth
                            + " withHistory " + with + " withoutHistory " + without + " fen " + history.toFen());
                }
            }
        }
        System.out.println("TT-REP-SCAN positions scanned " + scanned + " at depth " + depth);
    }

    private static List<String> pgnMoves(Path file) throws Exception {
        String text = Files.readString(file).replaceAll("(?m)^\\[.*\\]\\s*$", "").replaceAll("\\{[^}]*\\}", " ");
        Board board = new Board();
        List<String> ucis = new ArrayList<>();
        for (String token : text.trim().split("\\s+")) {
            if (token.isEmpty() || token.matches("\\d+\\.+") || token.matches("1-0|0-1|1/2-1/2|\\*")) {
                continue;
            }
            Move move = SanConverter.fromSan(token.replaceAll("^\\d+\\.+", ""), board);
            ucis.add(SanConverter.toUci(move));
            board.makeMove(move);
        }
        return ucis;
    }
}
