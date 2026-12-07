package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.notation.SanConverter;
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
 * not a fix and it is not a specification: it asserts that a transposition-table score computed while the
 * game history made a descendant a third occurrence (a repetition draw against the game, which the table key
 * does not contain) is returned as a cutoff by a later visit of the same position on a path without that
 * history, with no node searched. If a later change to the table or the search makes these assertions fail,
 * that is the signal to re-read the #287 record, not necessarily a regression.
 *
 * <p>The table is driven directly. {@code alphaBeta} is called by reflection at ply 0 on a cleared 1 MB table
 * and a fresh {@link Searcher} (default flags, contempt 0, classical evaluator, check-extension allowance 4), so
 * no iterative deepening, aspiration window, warm killer or history table is involved and the result does not
 * depend on move ordering. The no-history board is built from the FEN of the history board, so the halfmove
 * clock, castling rights and en passant square are identical and the only difference is the zobrist history
 * that {@link Board#isRepetitionDraw()} reads. No score in these cases is in the mate range.
 *
 * <p>What this establishes: the table hands a history-derived EXACT or LOWER_BOUND score to a probe of the same
 * position that has no history, unsearched, while cold and warm no-history controls return the cold score. In
 * the search and the evaluator the only reader of the zobrist history is {@code Board.isRepetitionDraw()}
 * (called from {@code alphaBeta} and from {@code quiescence} at qPly above 0), so a with-history and a
 * no-history search of one FEN can differ only through it.
 *
 * <p>What it does not establish: that a real game reaches the position on a path without that history. The
 * no-history probe is a constructed state (same FEN and clock, empty history). Within one game the repetition
 * counts only grow between root moves, and an irreversible move makes the earlier positions unreachable, so how
 * often a real search sees such an entry on a different path is the open frequency question of #287.
 *
 * <p>Step 4 deviation from the written plan: the plan compares each stored entry with a cold no-history search
 * of that node at the entry's depth. That comparison flags differences unrelated to the history. In game A with
 * the root at ply 122 and depth 8, the stored entry two plies down is -1056, while a cold no-history search of
 * that node gives -2006 and a cold search with the path history also gives -2006. The walk below therefore
 * compares the history table with the table of a no-history search of the same root, which isolates the
 * history because the search is deterministic.
 *
 * <p>Fixtures are the last plies of game 2500_black of the 2026-11-27 manual games (the game of
 * {@code MateTtRepetitionRegressionTest}, plies 106 to 125), the 1600_black game (plies 46 to 56), and a
 * hand-made rook shuffle. The scan that found the game positions is {@link #scanArchivedGames()}.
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
    private static final String SHUFFLE_ANCHOR = "6k1/5pp1/7p/8/8/8/5PPP/3R2K1 w - - 0 1";
    private static final List<String> SHUFFLE_MOVES = List.of("d1d2", "g8h7", "d2d1", "h7g8", "d1d2", "g8h7", "d2d1");

    /** One run of alphaBeta at ply 0: the score and the two counters that show whether anything was searched. */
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

    private static Run search(TranspositionTable table, Board board, int depth, int alpha, int beta) throws Exception {
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(table);
        board.setSearchMode(true);
        board.markSearchRoot();
        Method alphaBeta = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class,
                int.class, int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
        alphaBeta.setAccessible(true);
        int score = (int) alphaBeta.invoke(searcher, board, depth, 0, alpha, beta, (BooleanSupplier) () -> false,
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

    /**
     * Steps 2 and 3 of the #287 plan on one position and one window. The history search fills the table, the
     * no-history search then runs on that same table, and two controls run without the history-derived entry:
     * the same call on a cleared table, and the same call on a table warmed by a no-history search.
     */
    private record Reproduction(Run withHistory, String storedEntry, int storedScore, Run reuseWithoutHistory,
                                Run coldWithoutHistory, Run clearedControl, Run warmWithoutHistoryControl,
                                Run coldWithHistory) {
    }

    private static Reproduction reproduce(String anchor, List<String> moves, int depth, int alpha, int beta)
            throws Exception {
        TranspositionTable table = new TranspositionTable(1);
        Board history = withHistory(anchor, moves);
        Run withHistoryRun = search(table, history, depth, alpha, beta);
        String stored = entry(table, history);
        int storedScore = storedScore(table, history);

        Run reuse = search(table, withoutHistory(history), depth, alpha, beta);

        Run cold = search(new TranspositionTable(1), withoutHistory(history), depth, alpha, beta);

        table.clear();
        Run cleared = search(table, withoutHistory(history), depth, alpha, beta);

        TranspositionTable warmNoHistory = new TranspositionTable(1);
        search(warmNoHistory, withoutHistory(history), depth, alpha, beta);
        Run warmReuse = search(warmNoHistory, withoutHistory(history), depth, alpha, beta);

        Run coldWithHistory = search(new TranspositionTable(1), withHistory(anchor, moves), depth, alpha, beta);
        return new Reproduction(withHistoryRun, stored, storedScore, reuse, cold, cleared, warmReuse, coldWithHistory);
    }

    private static void assertReusedWithoutSearching(Reproduction r, String message) {
        assertEquals(r.storedScore(), r.reuseWithoutHistory().score(), message + ": reuse returns the stored score");
        assertEquals(1, r.reuseWithoutHistory().ttHits(), message + ": one table hit");
        assertEquals(0, r.reuseWithoutHistory().nodes(), message + ": no node searched, so no move ordering involved");
        assertNotEquals(r.storedScore(), r.coldWithoutHistory().score(),
                message + ": a cold no-history search returns something else");
        // Controls.
        assertEquals(r.coldWithoutHistory(), r.clearedControl(),
                message + ": on a cleared table the call returns the cold no-history result");
        // ttHits can be above 0 here: it counts interior transpositions found during the search, not a root cutoff.
        assertTrue(r.clearedControl().nodes() > 0, message + ": the cleared table forces a search");
        assertEquals(r.coldWithoutHistory().score(), r.warmWithoutHistoryControl().score(),
                message + ": reuse of a no-history entry gives the cold no-history score");
        assertEquals(1, r.warmWithoutHistoryControl().ttHits(), message + ": the warm control hit the table too");
        assertEquals(r.withHistory(), r.coldWithHistory(), message + ": the history search is deterministic");
        assertTrue(Math.abs(r.storedScore()) < MATE_RANGE_MIN && Math.abs(r.coldWithoutHistory().score()) < MATE_RANGE_MIN,
                message + ": outside the mate range, where #337 already rejects table cutoffs");
    }

    /**
     * Game 2500_black ply 124, White to move. With the game history Kg3-h2 is the third occurrence of a position,
     * so the position scores 0 although White is two bishops down. Without the history it scores about -1000.
     * Observed (depth: with history, cold without): 4: 0, -1009; 6: 0, -1046; 8: 0, -1076. The entry stored with
     * the history is EXACT at the searched depth with score 0, and the no-history call returns it unsearched.
     */
    @Test
    void gameTwoThousandFiveHundredPly124RepetitionScoreIsReusedWithoutTheHistory() throws Exception {
        for (int depth : new int[]{4, 6, 8}) {
            Reproduction r = reproduce(GAME_A_ANCHOR, GAME_A_MOVES, depth, -WIDE, WIDE);
            String message = "game A ply 124 depth " + depth;
            assertEquals(0, r.withHistory().score(), message + ": the third occurrence is a draw");
            assertEquals("EXACT d=" + depth + " s=0", r.storedEntry().substring(0, r.storedEntry().indexOf(" mv=")),
                    message);
            assertTrue(r.coldWithoutHistory().score() < -500, message + ": the position is lost without the draw");
            assertReusedWithoutSearching(r, message);
        }
    }

    /** The same position in a window where the stored entry is a lower bound: 0 is at or above beta, so it cuts. */
    @Test
    void gameTwoThousandFiveHundredPly124LowerBoundFromTheRepetitionCutsWithoutTheHistory() throws Exception {
        Reproduction r = reproduce(GAME_A_ANCHOR, GAME_A_MOVES, 6, -200, -100);
        assertTrue(r.storedEntry().startsWith("LOWER_BOUND d=6 s=0"), r.storedEntry());
        assertEquals(0, r.withHistory().score());
        assertEquals(0, r.reuseWithoutHistory().score());
        assertEquals(1, r.reuseWithoutHistory().ttHits());
        assertEquals(0, r.reuseWithoutHistory().nodes());
        assertTrue(r.coldWithoutHistory().score() < -100, "cold, the position fails low: " + r.coldWithoutHistory());
        assertEquals(r.coldWithoutHistory(), r.clearedControl());
    }

    /** Control: a window in which the stored bound does not apply returns the same score with and without the history. */
    @Test
    void gameTwoThousandFiveHundredPly124WindowAboveBothScoresShowsNoDifference() throws Exception {
        Reproduction r = reproduce(GAME_A_ANCHOR, GAME_A_MOVES, 6, 100, 200);
        assertTrue(r.storedEntry().startsWith("UPPER_BOUND d=6"), r.storedEntry());
        assertEquals(r.coldWithoutHistory().score(), r.reuseWithoutHistory().score(),
                "both fail low at alpha, so the history is not visible in this window");
    }

    /** Hand-made shuffle: Black, a rook down, completes the third occurrence. Observed: 4: 0, -605; 6: 0, -624. */
    @Test
    void rookShuffleRepetitionScoreIsReusedWithoutTheHistory() throws Exception {
        for (int depth : new int[]{4, 6}) {
            Reproduction r = reproduce(SHUFFLE_ANCHOR, SHUFFLE_MOVES, depth, -WIDE, WIDE);
            String message = "shuffle depth " + depth;
            assertEquals(0, r.withHistory().score(), message);
            assertTrue(r.coldWithoutHistory().score() < -500, message);
            assertReusedWithoutSearching(r, message);
        }
    }

    /**
     * Cases where the repetition is not the root's immediate choice. Game A ply 125 (the position after the third
     * occurrence) at depth 8: 1058 with the history, 1069 without. Game 1600_black ply 56 at depth 8: -821 with,
     * -797 without. Both entries are EXACT and are reused unsearched. For these two the history-dependence is
     * established (the history is the only input that differs) but the repetition draw inside the tree is not
     * instrumented, so the mechanism is inferred from the history-dependent input and not observed.
     */
    @Test
    void smallerHistoryDependentScoresAreAlsoReusedWithoutTheHistory() throws Exception {
        List<String> ply125 = new ArrayList<>(GAME_A_MOVES);
        ply125.add("g3h2");
        Reproduction a125 = reproduce(GAME_A_ANCHOR, ply125, 8, -WIDE, WIDE);
        assertNotEquals(a125.withHistory().score(), a125.coldWithoutHistory().score());
        assertReusedWithoutSearching(a125, "game A ply 125 depth 8");

        Reproduction c56 = reproduce(GAME_C_ANCHOR, GAME_C_MOVES, 8, -WIDE, WIDE);
        assertNotEquals(c56.withHistory().score(), c56.coldWithoutHistory().score());
        assertReusedWithoutSearching(c56, "game C ply 56 depth 8");
    }

    /**
     * Step 4: walk the principal path stored by a history search and compare each entry with the entry the same
     * root stores without history. Returns the indexes (0 is the root) of the nodes whose entries differ.
     */
    private static List<Integer> divergentPathNodes(String anchor, List<String> moves, int depth, int[] rootScores)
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
     * are identical with and without the history, at depth 6 and 8 in game A and depth 6 in the shuffle. The
     * side that is ahead can leave the line before the repetition, so the repeated score is not selected by the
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
     * LOWER_BOUND depth 3 score 0 at the ply 124 position (depth 6 leaves depth 1, score 0). Cold and without the
     * history that position is lost by about a thousand centipawns. A no-history probe at depth 3 in a window
     * whose beta is below 0 is cut by that bound and returns 0 with one hit and no node, where a cold
     * no-history search fails low. The ancestor's own root score is the same with and without the history
     * (see {@link #ancestorsAboveTheRepeatedPositionAreNotAffectedOnThesePositions()}).
     */
    @Test
    void ancestorSearchStoresARepetitionLowerBoundAtTheRepeatedPositionAndItCutsWithoutTheHistory() throws Exception {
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
