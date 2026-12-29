package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;
import coeusyk.game.chess.core.syzygy.WDLResult;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.lang.reflect.Method;
import java.net.URISyntaxException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

/** The search with local tables: those of src/test/resources/syzygy, three pieces and KPvKP. */
class LocalSyzygySearchTest {

    private static final int TB_WIN = Searcher.MATE_SCORE - 2 * Searcher.MAX_PLY;
    private static final int TB_RANGE = TB_WIN - Searcher.MAX_PLY;

    private static Path fixtures() {
        try {
            return Path.of(LocalSyzygySearchTest.class.getResource("/syzygy/expected.txt").toURI()).getParent();
        } catch (URISyntaxException e) {
            throw new IllegalStateException(e);
        }
    }

    private static SyzygyTables tables() {
        return SyzygyTables.open(fixtures().toString());
    }

    /** The WDL files alone. */
    private static SyzygyTables wdlTables() throws IOException {
        Path folder = Files.createTempDirectory(fixtures().getParent().getParent(), "syzygy-");
        try (DirectoryStream<Path> files = Files.newDirectoryStream(fixtures(), "*.rtbw")) {
            for (Path file : files) Files.copy(file, folder.resolve(file.getFileName()));
        }
        return SyzygyTables.open(folder.toString());
    }

    /** The local prober, with a count of what the search asks of it below the root. */
    private static final class Watched implements SyzygyProber {
        private final SyzygyProber delegate;
        int interiorProbes;
        final List<String> wrongProbes = new ArrayList<>();
        final int[] probesByPieces = new int[33];

        Watched(SyzygyTables tables) {
            this.delegate = new LocalSyzygyProber(tables, true);
        }

        Watched(SyzygyProber delegate) {
            this.delegate = delegate;
        }

        @Override public WDLResult probeWDL(Board board) {
            interiorProbes++;
            boolean[] castling = board.getCastlingAvailability();
            int pieces = Long.bitCount(board.getAllOccupancy());
            probesByPieces[pieces]++;
            if (board.getHalfmoveClock() != 0 || castling[0] || castling[1] || castling[2] || castling[3]
                    || pieces > delegate.getPieceLimit()) {
                wrongProbes.add(board.toFen());
            }
            return delegate.probeWDL(board);
        }
        @Override public DTZResult probeDTZ(Board board) { return delegate.probeDTZ(board); }
        @Override public boolean isAvailable() { return delegate.isAvailable(); }
        @Override public int getPieceLimit() { return delegate.getPieceLimit(); }
        @Override public RootRanking rankRootMoves(Board board, List<Move> moves) {
            return delegate.rankRootMoves(board, moves);
        }
    }

    /** Answers every probe below the root with one value, for a set of pieces no table has. */
    private static final class Constant implements SyzygyProber {
        private final WDLResult answer;
        private final int limit;

        Constant(WDLResult answer, int limit) {
            this.answer = answer;
            this.limit = limit;
        }

        @Override public WDLResult probeWDL(Board board) { return answer; }
        @Override public DTZResult probeDTZ(Board board) { return DTZResult.INVALID; }
        @Override public boolean isAvailable() { return true; }
        @Override public int getPieceLimit() { return limit; }
    }

    private static Searcher searcher(SyzygyProber prober) {
        Searcher searcher = new Searcher();
        searcher.setSyzygyProber(prober);
        return searcher;
    }

    private static Searcher searcher(SyzygyTables tables) {
        return searcher(new LocalSyzygyProber(tables, true));
    }

    private static String uci(Move move) {
        String promotion = move.reaction != null && move.reaction.startsWith("promote-")
                ? move.reaction.substring("promote-".length()) : "";
        return "" + (char) ('a' + move.startSquare % 8) + (8 - move.startSquare / 8)
                + (char) ('a' + move.targetSquare % 8) + (8 - move.targetSquare / 8) + promotion;
    }

    private static List<Move> legalMoves(Board board) {
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        return moves;
    }

    private static Move move(Board board, String uci) {
        return legalMoves(board).stream().filter(m -> uci(m).equals(uci)).findFirst().orElseThrow();
    }

    // ==================== Root ====================

    @Test
    void aMateInTwoIsFoundAtARankedRoot() {
        SyzygyTables tables = tables();
        String[][] mates = {{"5R2/8/8/8/1K6/8/8/k7 w - - 0 1", "b4b3"}, {"8/8/7R/8/8/6K1/8/5k2 w - - 0 1", "h6e6"},
                {"2K5/k7/8/8/8/8/8/5R2 w - - 0 1", "f1f6"}};
        for (String[] mate : mates) {
            SearchResult result = searcher(tables).searchDepth(new Board(mate[0]), 6);
            assertEquals(Searcher.MATE_SCORE - 3, result.scoreCp(), mate[0]);
            assertEquals(mate[1], uci(result.bestMove()), mate[0]);
        }
    }

    /** Without DTZ tables the root is winning, so nodes below it are probed, and their scores must not hide a mate. */
    @Test
    void aMateInTwoIsFoundWhileTheSearchProbesBelowTheRoot() throws IOException {
        SyzygyTables tables = wdlTables();
        for (String fen : new String[] {"7k/8/4P1K1/8/8/8/8/8 w - - 0 1", "8/6P1/1p6/8/5K1k/8/8/8 w - - 0 1",
                "7k/5P2/2p5/6K1/8/8/8/8 w - - 0 1", "7k/P7/8/3p1K2/8/8/8/8 w - - 0 1",
                "1k6/3P4/8/1K4p1/8/8/8/8 w - - 0 1"}) {
            Watched prober = new Watched(tables);
            SearchResult result = searcher(prober).searchDepth(new Board(fen), 8);
            assertEquals(Searcher.MATE_SCORE - 3, result.scoreCp(), fen);
            assertTrue(prober.interiorProbes > 0, "nothing was probed below the root: " + fen);
            assertEquals(List.of(), prober.wrongProbes);
        }
    }

    @Test
    void goMateOneAnswers() {
        String[][] mates = {{"7k/8/6K1/8/8/8/1R6/8 w - - 0 1", "b2b8"}, {"k7/8/1K6/8/8/8/8/7R w - - 0 1", "h1h8"}};
        for (String[] mate : mates) {
            Searcher searcher = searcher(tables());
            searcher.setMateLimit(1);
            SearchResult result = searcher.iterativeDeepening(new Board(mate[0]), 20);
            assertTrue(searcher.isMateWithinLimit(result.scoreCp()), mate[0]);
            assertEquals(mate[1], uci(result.bestMove()));
            assertTrue(result.depthReached() < 5, "the search ends at the mate");
        }
    }

    @Test
    void aMateSearchIsNotNarrowedByTheTables() {
        // The position has occurred before, so the ranking keeps only the promotions. The mate in 2 starts with g5g6.
        Board board = new Board("7k/3P4/8/6K1/8/8/8/8 w - - 0 1");
        for (String move : "g5h6 h8g8 h6g5 g8h8".split(" ")) board.makeMove(move(board, move));
        Board root = board.snapshotForSearch().newBoard();
        List<Move> kept = legalMoves(root);
        new LocalSyzygyProber(tables(), true).rankRootMoves(root, kept);
        assertFalse(kept.stream().anyMatch(m -> uci(m).equals("g5g6")));

        Searcher searcher = searcher(tables());
        searcher.setMateLimit(2);
        SearchResult result = searcher.iterativeDeepening(root, 8);
        assertEquals(Searcher.MATE_SCORE - 3, result.scoreCp());
        assertEquals("g5g6", uci(result.bestMove()));
    }

    @Test
    void multiPvLinesAreTheKeptMovesAndNoMore() {
        List<IterationInfo> lines = new ArrayList<>();
        Searcher searcher = searcher(tables());
        searcher.setMultiPV(4);
        // One move wins, so there is one line.
        searcher.iterativeDeepening(new Board("8/8/3k4/8/2K5/5P2/8/8 w - - 0 1"), 4, () -> false, () -> false,
                lines::add);
        assertEquals(4, lines.size());
        for (IterationInfo line : lines) {
            assertEquals(1, line.multipv());
            assertEquals("c4d4", uci(line.pv().get(0)));
        }

        lines.clear();
        searcher = searcher(tables());
        searcher.setMultiPV(2);
        searcher.iterativeDeepening(new Board("7k/8/6K1/8/8/8/1R6/8 w - - 0 1"), 3, () -> false, () -> false,
                lines::add);
        IterationInfo first = lines.get(lines.size() - 2);
        IterationInfo second = lines.get(lines.size() - 1);
        assertEquals(1, first.multipv());
        assertEquals(2, second.multipv());
        assertEquals(Searcher.MATE_SCORE - 1, first.scoreCp());
        assertTrue(second.scoreCp() <= first.scoreCp());
    }

    @Test
    void searchMovesAreRankedAmongThemselves() {
        Board board = new Board("8/8/8/8/8/4k3/8/Q3K3 w - - 0 80");
        Searcher searcher = searcher(tables());
        searcher.setSearchMoves(List.of(move(board, "a1d4"), move(board, "a1h8")));
        assertEquals("a1h8", uci(searcher.searchDepth(board, 4).bestMove()), "the draw is not searched");
        searcher.setSearchMoves(List.of(move(board, "a1d4")));
        assertEquals("a1d4", uci(searcher.searchDepth(board, 4).bestMove()), "unless it is all there is");
    }

    @Test
    void theFallbackOfAStoppedSearchStaysInTheKeptMoves() throws IOException {
        SyzygyTables tables = tables();
        int narrowed = 0;
        for (String line : Files.readAllLines(fixtures().resolve("expected.txt"))) {
            Board board = new Board(line.substring(0, line.indexOf('|')));
            List<Move> kept = legalMoves(board);
            int legal = kept.size();
            new LocalSyzygyProber(tables, true).rankRootMoves(board, kept);
            if (kept.size() == legal) continue;
            narrowed++;
            SearchResult result = searcher(tables).iterativeDeepening(board, 4, () -> true);
            assertEquals(0, result.depthReached());
            assertTrue(kept.stream().anyMatch(m -> uci(m).equals(uci(result.bestMove()))), line);
        }
        assertTrue(narrowed > 50, "only " + narrowed + " positions with a choice");
    }

    @Test
    void aWinTheFiftyMoveRuleDrawsIsNotReportedAsAWin() throws IOException {
        for (SyzygyTables tables : new SyzygyTables[] {tables(), wdlTables()}) {
            Searcher searcher = searcher(tables);
            TranspositionTable shared = new TranspositionTable(4);
            searcher.setSharedTranspositionTable(shared);
            assertTrue(searcher.searchDepth(new Board("8/8/8/8/8/4k3/8/Q3K3 w - - 0 80"), 6).scoreCp() > 500);
            assertEquals(0, searcher.searchDepth(new Board("8/8/8/8/8/4k3/8/Q3K3 w - - 98 80"), 4).scoreCp(),
                    "after the same placement was searched at clock 0");
        }
    }

    // White has the queen. Each round e5f5 c6c1 f5e5 c1c6 returns to the starting position.
    private static final String SHUFFLE = "8/8/2Q5/4k3/8/8/8/4K3 b - - 0 1";

    @Test
    void theHistoryOfTheGameIsRespected() {
        Board board = new Board(SHUFFLE);
        for (String move : "e5f5 c6c1 f5e5 c1c6 e5f5 c6c1 f5e5".split(" ")) board.makeMove(move(board, move));
        Board root = board.snapshotForSearch().newBoard();

        List<Move> kept = legalMoves(root);
        List<Move> withoutHistory = legalMoves(root);
        LocalSyzygyProber prober = new LocalSyzygyProber(tables(), true);
        prober.rankRootMoves(root, kept);
        prober.rankRootMoves(new Board(root.toFen()), withoutHistory);
        assertTrue(kept.size() < withoutHistory.size(), "after a repetition only the fastest wins are left");
        assertFalse(kept.stream().anyMatch(m -> uci(m).equals("c1c6")), "c1c6 would be the third occurrence");

        SearchResult result = searcher(tables()).searchDepth(root, 4);
        assertNotEquals("c1c6", uci(result.bestMove()));
        assertTrue(result.scoreCp() > 0, "score " + result.scoreCp());
    }

    // ==================== Below the root ====================

    @Test
    void nodesBelowTheRootAreProbedOnlyWhereTheTablesDoNotSettleIt() throws IOException {
        String won = "4k3/8/8/8/8/4K3/4P3/8 w - - 0 1";
        Watched ranked = new Watched(tables());
        searcher(ranked).searchDepth(new Board(won), 8);
        assertEquals(0, ranked.interiorProbes, "ranked with DTZ");

        SyzygyTables wdlOnly = wdlTables();
        Watched winning = new Watched(wdlOnly);
        searcher(winning).searchDepth(new Board(won), 8);
        assertTrue(winning.interiorProbes > 0);

        Watched drawn = new Watched(wdlOnly);
        searcher(drawn).searchDepth(new Board("8/8/8/5k2/8/8/4P3/4K3 w - - 0 1"), 8);
        assertEquals(0, drawn.interiorProbes, "a drawn root is settled by the WDL tables");
    }

    @Test
    void onlyPositionsTheTablesAnswerForAreProbed() {
        Watched prober = new Watched(new Constant(WDLResult.INVALID, 7));
        Board board = new Board("r3k3/7p/8/8/8/8/P7/R3K2R w KQq - 0 1");
        searcher(prober).searchDepth(board, 7);
        assertTrue(prober.interiorProbes > 0);
        assertEquals(List.of(), prober.wrongProbes);
    }

    @Test
    void theProbeDepthAppliesAtTheLargestPieceCountOnly() {
        String fiveMen = "4k3/3p4/8/8/8/8/2PP4/4K3 w - - 0 1";
        Watched shallow = new Watched(new Constant(WDLResult.INVALID, 4));
        searcher(shallow).searchDepth(new Board(fiveMen), 9);
        assertTrue(shallow.probesByPieces[4] > 0);

        Watched deep = new Watched(new Constant(WDLResult.INVALID, 4));
        Searcher searcher = searcher(deep);
        searcher.setSyzygyProbeDepth(100);
        searcher.searchDepth(new Board(fiveMen), 9);
        assertEquals(0, deep.probesByPieces[4]);
        assertTrue(deep.probesByPieces[3] > 0, "below the largest count the depth does not apply");
    }

    private static int alphaBeta(Searcher searcher, Board board, int depth, int ply, int alpha, int beta)
            throws Exception {
        Method method = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class,
                int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
        method.setAccessible(true);
        // The limit on nodes probed below the root is set by the start of a search.
        searcher.searchDepth(new Board("8/8/8/4k3/8/8/8/4K3 w - - 0 1"), 1);
        return (int) method.invoke(searcher, board, depth, ply, alpha, beta, (BooleanSupplier) () -> false, false, 0, 0,
                false);
    }

    @Test
    void aTableValueIsABoundThatCutsOnlyWhenItCan() throws Exception {
        // Not a table position: the stub claims what it likes, and the material would say otherwise.
        String fen = "4k3/8/8/8/8/8/8/R3K3 w - - 0 1";
        int ply = 3;

        Board board = new Board(fen);
        board.setSearchMode(true);
        TranspositionTable table = new TranspositionTable(1);
        Searcher searcher = searcher(new Constant(WDLResult.win(), 7));
        searcher.setSharedTranspositionTable(table);
        assertEquals(TB_WIN - ply, alphaBeta(searcher, board, 4, ply, 100, 101), "a win is above beta");
        long stored = table.probeData(board.getZobristHash());
        assertEquals(TTBound.LOWER_BOUND, TranspositionTable.boundOf(stored));
        assertEquals(TB_WIN, TranspositionTable.scoreOf(stored), "stored as seen from the node");
        assertEquals(10, TranspositionTable.depthOf(stored));

        searcher = searcher(new Constant(WDLResult.loss(), 7));
        searcher.setSharedTranspositionTable(new TranspositionTable(1));
        assertEquals(-TB_WIN + ply, alphaBeta(searcher, board, 4, ply, 100, 101), "a loss is below alpha");

        searcher = searcher(new Constant(WDLResult.draw(), 7));
        searcher.setSharedTranspositionTable(new TranspositionTable(1));
        assertEquals(0, alphaBeta(searcher, board, 4, ply, -2000, 2000), "a draw is exact, at a PV node too");

        // At a PV node a bound that does not cut holds the score of the search on its side.
        searcher = searcher(new Constant(WDLResult.loss(), 7));
        searcher.setSharedTranspositionTable(new TranspositionTable(1));
        assertEquals(-TB_WIN + ply, alphaBeta(searcher, board, 4, ply, -Searcher.MATE_SCORE, Searcher.MATE_SCORE),
                "a rook up, and still no better than the tables say");
        searcher = searcher(new Constant(WDLResult.win(), 7));
        searcher.setSharedTranspositionTable(new TranspositionTable(1));
        assertEquals(TB_WIN - ply, alphaBeta(searcher, board, 4, ply, -2000, Searcher.MATE_SCORE),
                "no worse than the tables say");
    }

    @Test
    void tableScoresAreAdjustedByPlyInTheTableAndNeverCountAsExact() {
        for (int ply : new int[] {1, 7, 40}) {
            int win = TB_WIN - ply;
            assertEquals(TB_WIN, Searcher.scoreToTT(win, ply));
            assertEquals(win, Searcher.scoreFromTT(TB_WIN, ply));
            assertEquals(-TB_WIN, Searcher.scoreToTT(-win, ply));
            assertEquals(-win, Searcher.scoreFromTT(-TB_WIN, ply));
        }
        Move move = new Move(0, 1);
        assertFalse(Searcher.isExactRootScore(move, TB_WIN - 1, -1_000_000, 1_000_000));
        assertFalse(Searcher.isExactRootScore(move, -TB_RANGE, -1_000_000, 1_000_000));
        assertTrue(Searcher.isExactRootScore(move, TB_RANGE - 1, -1_000_000, 1_000_000));
    }

    @Test
    void theNodeAccountingIdentitiesHoldWithProbesBelowTheRoot() throws IOException {
        SyzygyTables tables = tables();
        long returns = 0;
        for (String fen : new String[] {"4k3/3p4/8/8/8/8/2PP4/4K3 w - - 0 1", "4k3/4p3/8/8/8/8/3PP3/4K3 w - - 0 1",
                "4k3/8/8/3r4/2P5/8/8/4K3 w - - 0 1"}) {
            for (SyzygyTables set : new SyzygyTables[] {tables, wdlTables()}) {
                Searcher searcher = searcher(set);
                SearchResult result = searcher.searchDepth(new Board(fen), 9);
                NodeAccounting a = searcher.nodeAccounting(result);
                assertEquals(0, a.entryResidual(), fen);
                assertEquals(0, a.callResidual(), fen);
                assertEquals(0, a.quiescenceResidual(), fen);
                returns += a.syzygyReturns();
            }
        }
        assertTrue(returns > 0, "no probe returned");
    }

    // ==================== Conversion ====================

    /**
     * Plays White with the search against a Black that holds out as long as the DTZ tables let it, and requires mate
     * under the FIDE rules.
     */
    private static void convert(SyzygyTables white, String fen, int depth) {
        SyzygyProbe defence = new SyzygyProbe(tables());
        TranspositionTable shared = new TranspositionTable(4);
        Board game = new Board(fen);
        StringBuilder played = new StringBuilder();
        for (int ply = 0; ply < 200; ply++) {
            if (game.isCheckmate()) {
                assertEquals(1, ply % 2, "White mates: " + played);
                return;
            }
            if (game.isStalemate() || game.isThreefoldRepetition() || game.isFiftyMoveRuleDraw()
                    || game.isInsufficientMaterial()) {
                fail("drawn after " + ply + " plies: " + game.toFen() + " " + played);
            }
            Move next;
            if (ply % 2 == 0) {
                Searcher searcher = searcher(white);
                searcher.setSharedTranspositionTable(shared);
                next = searcher.searchDepth(game.snapshotForSearch().newBoard(), depth).bestMove();
            } else {
                next = null;
                int resistance = Integer.MIN_VALUE;
                for (Move move : legalMoves(game)) {
                    game.makeMove(move);
                    int dtz = defence.dtz(game);
                    game.unmakeMove();
                    // A draw is best, then the longest wait for the next capture or pawn move.
                    int value = dtz <= 0 ? Integer.MAX_VALUE : dtz;
                    if (value > resistance) {
                        resistance = value;
                        next = move;
                    }
                }
            }
            played.append(uci(next)).append(' ');
            game.makeMove(next);
        }
        fail("no mate: " + played);
    }

    @Test
    void rookAndPawnEndingsAreWonWithDtzAndWithWdlTables() throws IOException {
        for (SyzygyTables white : new SyzygyTables[] {tables(), wdlTables()}) {
            for (String fen : new String[] {"8/8/8/4k3/8/8/8/R3K3 w - - 0 1", "4k3/8/8/8/8/4K3/4P3/8 w - - 0 1",
                    "8/2k5/8/8/8/8/3PK3/8 w - - 0 1"}) {
                convert(white, fen, 8);
            }
        }
    }
}
