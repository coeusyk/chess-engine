package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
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
import java.io.UncheckedIOException;
import java.net.URISyntaxException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

/** The search with local tables: those of src/test/resources/syzygy, three pieces and KPvKP. */
class LocalSyzygySearchTest {

    /** Five pieces, one more than the tables hold. d4xc5 leads into them. */
    private static final String OUTSIDE = "4k3/8/8/2pp4/3P4/8/8/4K3 w - - 0 1";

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

    /** The local prober, with a count of the probes the search asks of it below the root. */
    private static final class Watched implements SyzygyProber {
        private final SyzygyProber delegate;
        int interiorProbes;

        Watched(SyzygyTables tables) {
            this.delegate = new LocalSyzygyProber(tables, true);
        }

        @Override public WDLResult probeWDL(Board board) {
            interiorProbes++;
            return delegate.probeWDL(board);
        }
        @Override public DTZResult probeDTZ(Board board) { return delegate.probeDTZ(board); }
        @Override public boolean isAvailable() { return delegate.isAvailable(); }
        @Override public int getPieceLimit() { return delegate.getPieceLimit(); }
        @Override public boolean allowsInteriorProbing() { return delegate.allowsInteriorProbing(); }
        @Override public boolean rankRootMoves(Board board, List<Move> moves) {
            return delegate.rankRootMoves(board, moves);
        }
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

    /** The number of root moves the search has to choose from: its MultiPV lines at depth 1. */
    private static int rootMovesSearched(Searcher searcher, String fen) {
        List<IterationInfo> lines = new ArrayList<>();
        searcher.setMultiPV(500);
        searcher.iterativeDeepening(new Board(fen), 1, () -> false, () -> false, lines::add);
        return lines.size();
    }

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
    void theRankingOfAnEarlierSearchDoesNotNarrowTheNextOne() {
        Searcher searcher = searcher(tables());
        assertEquals(1, rootMovesSearched(searcher, "8/8/3k4/8/2K5/5P2/8/8 w - - 0 1"));
        assertEquals(legalMoves(new Board(OUTSIDE)).size(), rootMovesSearched(searcher, OUTSIDE));
    }

    @Test
    void castlingRightsAtTheRootLeaveAllMoves() {
        // The black king attacks a1. Without the right, the moves that lose the rook are not searched.
        String fen = "8/8/8/8/8/8/1k6/R3K3 w Q - 0 1";
        int legal = legalMoves(new Board(fen)).size();
        assertTrue(rootMovesSearched(searcher(tables()), fen.replace(" Q ", " - "))
                < legalMoves(new Board(fen.replace(" Q ", " - "))).size());
        assertEquals(legal, rootMovesSearched(searcher(tables()), fen));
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
    void searchMovesThatAllLoseAWonPositionAreObeyed() {
        // Black wins, and each of these three king moves loses.
        Board board = new Board("8/8/8/4p3/8/1P6/2K2k2/8 b - - 0 1");
        SyzygyProbe probe = new SyzygyProbe(tables());
        assertEquals(2, probe.wdl(board));
        List<Move> losing = new ArrayList<>();
        for (String uci : new String[] {"f2e1", "f2f1", "f2g1"}) {
            Move move = move(board, uci);
            board.makeMove(move);
            assertEquals(2, probe.wdl(board), uci);
            board.unmakeMove();
            losing.add(move);
        }
        Searcher searcher = searcher(tables());
        searcher.setSearchMoves(losing);
        String best = uci(searcher.searchDepth(board, 6).bestMove());
        assertTrue(losing.stream().anyMatch(m -> uci(m).equals(best)), best);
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
        // Fewer than all the others, so c1c6 is not all that the history drops.
        assertTrue(kept.size() < withoutHistory.size() - 1, "after a repetition only the fastest wins are left");
        assertFalse(kept.stream().anyMatch(m -> uci(m).equals("c1c6")), "c1c6 would be the third occurrence");

        SearchResult result = searcher(tables()).searchDepth(root, 4);
        assertNotEquals("c1c6", uci(result.bestMove()));
        assertTrue(result.scoreCp() > 0, "score " + result.scoreCp());
    }

    // ==================== Below the root ====================

    @Test
    void nothingIsProbedBelowTheRoot() throws IOException {
        for (SyzygyTables tables : new SyzygyTables[] {tables(), wdlTables()}) {
            for (String fen : new String[] {"4k3/8/8/8/8/4K3/4P3/8 w - - 0 1", OUTSIDE}) {
                Watched prober = new Watched(tables);
                searcher(prober).searchDepth(new Board(fen), 9);
                assertEquals(0, prober.interiorProbes, fen);
            }
        }
    }

    @Test
    void aRootOutsideTheTablesIsSearchedAsWithoutThem() {
        NnueNetwork network = network();
        for (boolean nnue : new boolean[] {false, true}) {
            Searcher without = new Searcher();
            Searcher with = searcher(tables());
            if (nnue) {
                without.setEvaluatorStrategy(new NnueEvaluator(network));
                with.setEvaluatorStrategy(new NnueEvaluator(network));
            }
            SearchResult expected = without.searchDepth(new Board(OUTSIDE), 9);
            SearchResult actual = with.searchDepth(new Board(OUTSIDE), 9);
            assertEquals(expected.nodesVisited(), actual.nodesVisited(), "nnue " + nnue);
            assertEquals(uci(expected.bestMove()), uci(actual.bestMove()), "nnue " + nnue);
            assertEquals(expected.scoreCp(), actual.scoreCp(), "nnue " + nnue);
        }
    }

    private static NnueNetwork network() {
        try {
            return NnueNetwork.load(Path.of(System.getProperty("basedir", "."), "..", "networks", "empyrean-1",
                    "empyrean-1.nnue"));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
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

    /**
     * With the WDL files alone the ranking keeps the result and promises no progress. These endings are easy enough for
     * the search to finish them.
     */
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
