package coeusyk.game.chess.core.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.net.URISyntaxException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The expected move sets are python-chess's values ranked by Fathom's rules, over the tables of
 * src/test/resources/syzygy.
 */
class LocalSyzygyProberTest {

    private static final String KQK = "8/8/8/8/8/4k3/8/Q3K3 w - - 0 80";
    private static final String KQK_CLOCK_98 = "8/8/8/8/8/4k3/8/Q3K3 w - - 98 80";

    private static Path fixtures() {
        try {
            return Path.of(LocalSyzygyProberTest.class.getResource("/syzygy/expected.txt").toURI()).getParent();
        } catch (URISyntaxException e) {
            throw new IllegalStateException(e);
        }
    }

    private static LocalSyzygyProber prober(boolean respect50MoveRule) {
        return new LocalSyzygyProber(SyzygyTables.open(fixtures().toString()), respect50MoveRule);
    }

    private static List<Move> legalMoves(Board board) {
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        return moves;
    }

    private static String uci(Move move) {
        String promotion = move.reaction != null && move.reaction.startsWith("promote-")
                ? move.reaction.substring("promote-".length()) : "";
        return "" + (char) ('a' + move.startSquare % 8) + (8 - move.startSquare / 8)
                + (char) ('a' + move.targetSquare % 8) + (8 - move.targetSquare / 8) + promotion;
    }

    private static Set<String> uci(List<Move> moves) {
        return moves.stream().map(LocalSyzygyProberTest::uci).collect(Collectors.toSet());
    }

    @Test
    void everyWinInTimeIsKeptAndTheOneDrawingMoveIsNot() {
        Board board = new Board(KQK);
        List<Move> moves = legalMoves(board);
        assertEquals(19, moves.size());
        assertTrue(prober(true).rankRootMoves(board, moves));
        assertEquals(18, moves.size());
        assertTrue(!uci(moves).contains("a1d4"), "Qd4 only draws");
        assertEquals(new Board(KQK).toFen(), board.toFen());
    }

    @Test
    void aWinTheFiftyMoveRuleDrawsKeepsItsFastestMoves() {
        Board board = new Board(KQK_CLOCK_98);
        List<Move> moves = legalMoves(board);
        assertTrue(prober(true).rankRootMoves(board, moves));
        assertEquals(Set.of("a1a4", "a1e5"), uci(moves));
    }

    @Test
    void withoutDtzTablesTheWdlTablesKeepEveryWinningMove() throws IOException {
        Path folder = Files.createTempDirectory(fixtures().getParent().getParent(), "syzygy-");
        Files.copy(fixtures().resolve("KQvK.rtbw"), folder.resolve("KQvK.rtbw"));
        LocalSyzygyProber wdlOnly = new LocalSyzygyProber(SyzygyTables.open(folder.toString()), true);
        Board board = new Board(KQK_CLOCK_98);
        List<Move> moves = legalMoves(board);
        assertTrue(wdlOnly.rankRootMoves(board, moves));
        assertEquals(18, moves.size(), "WDL cannot see the fifty-move rule coming");
    }

    @Test
    void castlingRightsAndMissingTablesLeaveTheMovesAlone() {
        for (String fen : new String[] { "4k3/8/8/8/8/8/8/R3K3 w Q - 0 1", "4k3/8/8/3r4/8/8/8/R3K3 w - - 0 1" }) {
            Board board = new Board(fen);
            List<Move> moves = legalMoves(board);
            int before = moves.size();
            assertFalse(prober(true).rankRootMoves(board, moves), fen);
            assertEquals(before, moves.size(), fen);
        }
    }

    @Test
    void aDrawnRootKeepsOnlyDrawingMoves() {
        Board board = new Board("8/8/6k1/8/8/8/1K2P3/8 b - - 0 1");
        List<Move> moves = legalMoves(board);
        assertTrue(prober(true).rankRootMoves(board, moves));
        assertEquals(Set.of("g6f6", "g6f5"), uci(moves));
    }

    /**
     * No committed table has a cursed win, so every KRvKP position with Black to move is a blessed loss here. Only
     * Rxh5 leaves those tables, for a real win.
     */
    private static SyzygyTables cursedRookTables() throws IOException {
        Path folder = Files.createTempDirectory(fixtures().getParent().getParent(), "syzygy-");
        for (String file : new String[] {"KPvK.rtbw", "KRvK.rtbw"}) {
            Files.copy(fixtures().resolve(file), folder.resolve(file));
        }
        SyzygyProbeTest.writeConstantTable(folder.resolve("KRvKP.rtbw"), -1, 9, 6, 4, 14);
        return SyzygyTables.open(folder.toString());
    }

    /**
     * White is to move for the second time with Kd1 and Kg8, and after d1e1 Black can bring the start position about a
     * third time. Without the rule that cursed win ranks like a real one, which is not kept either when it allows that.
     */
    @Test
    void aCursedWinThatLetsTheOpponentRepeatIsNotKeptWhileAnotherWins() throws IOException {
        Board board = new Board("7k/8/8/7p/8/8/8/4K2R w - - 0 1");
        play(board, "e1d1 h8g8 d1e1 g8h8 e1d1 h8g8");
        List<Move> kept = legalMoves(board);
        assertTrue(new LocalSyzygyProber(cursedRookTables(), false).rankRootMoves(board, kept));
        assertFalse(uci(kept).contains("d1e1"), "d1e1 allows a third occurrence: " + uci(kept));
        assertTrue(uci(kept).contains("d1c1"), "kept " + uci(kept));
    }

    @Test
    void withoutTheFiftyMoveRuleACursedWinIsKept() throws IOException {
        SyzygyTables tables = cursedRookTables();
        Board board = new Board("7k/8/8/7p/8/8/8/4K2R w - - 0 1");

        List<Move> moves = legalMoves(board);
        assertTrue(new LocalSyzygyProber(tables, true).rankRootMoves(board, moves));
        assertEquals(Set.of("h1h5"), uci(moves));

        moves = legalMoves(board);
        assertTrue(new LocalSyzygyProber(tables, false).rankRootMoves(board, moves));
        assertTrue(uci(moves).containsAll(Set.of("h1h5", "e1e2")), "kept " + uci(moves));
    }

    @Test
    void theEnPassantSquareDecidesTheValue() {
        LocalSyzygyProber prober = prober(true);
        assertEquals(WDLResult.win(), prober.probeWDL(new Board("8/8/4k3/pP6/4K3/8/8/8 w - a6 0 1")));
        assertEquals(WDLResult.draw(), prober.probeWDL(new Board("8/8/4k3/pP6/4K3/8/8/8 w - - 0 1")));
        assertEquals(WDLResult.draw(), prober.probeWDL(new Board("8/k7/8/Pp6/8/8/7K/8 w - b6 0 1")));
        assertEquals(WDLResult.loss(), prober.probeWDL(new Board("8/k7/8/Pp6/8/8/7K/8 w - - 0 1")));
    }

    /** No committed table has a cursed win, so a constant one stands in. */
    @Test
    void aCursedWinIsADrawUnderTheFiftyMoveRuleAndAWinWithoutIt() throws IOException {
        Path folder = Files.createTempDirectory(fixtures().getParent().getParent(), "syzygy-");
        SyzygyProbeTest.writeConstantTable(folder.resolve("KRvKP.rtbw"), 1, 9, 6, 4, 14);
        SyzygyTables tables = SyzygyTables.open(folder.toString());
        Board board = new Board("7k/8/8/7p/8/8/8/R3K3 w - - 0 1");
        assertEquals(WDLResult.draw(), new LocalSyzygyProber(tables, true).probeWDL(board));
        assertEquals(WDLResult.win(), new LocalSyzygyProber(tables, false).probeWDL(board));
    }

    /**
     * Found with real rook endings (#524): once a position has occurred twice, only the fastest wins used to be left, and
     * here the only one leads back into the shuffle, where ...Kf5 is the third occurrence and saves Black.
     */
    @Test
    void aWinThatLetsTheOpponentRepeatIsNotKeptWhileAnotherWins() throws IOException {
        Path wdlOnly = Files.createTempDirectory(fixtures().getParent().getParent(), "syzygy-");
        Files.copy(fixtures().resolve("KRvK.rtbw"), wdlOnly.resolve("KRvK.rtbw"));
        for (String tables : new String[] { fixtures().toString(), wdlOnly.toString() }) {
            Board board = new Board("8/8/3K4/5k2/8/8/8/6R1 w - - 0 1");
            play(board, "d6c7 f5e4 c7d6 e4f5 d6c7 f5e4");
            LocalSyzygyProber prober = new LocalSyzygyProber(SyzygyTables.open(tables), true);
            List<Move> kept = legalMoves(board);
            assertTrue(prober.rankRootMoves(board, kept));
            assertFalse(uci(kept).contains("c7d6"), "the fastest win allows ...Kf5, a third occurrence: " + uci(kept));
            assertFalse(kept.isEmpty());

            // Without the history the same move is the fastest win and stays.
            Board forgotten = new Board(board.toFen());
            List<Move> all = legalMoves(forgotten);
            assertTrue(prober.rankRootMoves(forgotten, all));
            assertTrue(uci(all).contains("c7d6"));
        }
    }

    /** Only Kd6 wins here, and after these moves ...Kb7 then is a third occurrence. A win that can be lost stays. */
    @Test
    void aWinTheOpponentCanRepeatStillRanksAboveTheDraws() throws IOException {
        Path wdlOnly = Files.createTempDirectory(fixtures().getParent().getParent(), "syzygy-");
        Files.copy(fixtures().resolve("KPvK.rtbw"), wdlOnly.resolve("KPvK.rtbw"));
        for (String tables : new String[] { fixtures().toString(), wdlOnly.toString() }) {
            Board board = new Board("8/1k6/3K4/8/2P5/8/8/8 w - - 0 1");
            play(board, "d6d5 b7b6 d5d6 b6b7 d6d5 b7b6");
            List<Move> kept = legalMoves(board);
            assertEquals(6, kept.size());
            assertTrue(new LocalSyzygyProber(SyzygyTables.open(tables), true).rankRootMoves(board, kept));
            assertEquals(Set.of("d5d6"), uci(kept), tables);
            play(board, "d5d6 b6b7");
            assertTrue(board.isThreefoldRepetition(), "the opponent can repeat");
        }
    }

    @Test
    void onTheHundredthHalfMoveAMateIsKeptAndWithoutOneTheFastestWins() {
        Board mate = new Board("7k/8/6K1/8/8/8/1R6/8 w - - 99 80");
        List<Move> moves = legalMoves(mate);
        assertTrue(prober(true).rankRootMoves(mate, moves));
        assertEquals(Set.of("b2b8"), uci(moves));

        Board none = new Board("8/8/8/8/8/4k3/8/Q3K3 w - - 99 80");
        moves = legalMoves(none);
        assertTrue(prober(true).rankRootMoves(none, moves));
        assertEquals(Set.of("a1a4", "a1e5"), uci(moves));
    }

    /** As in Fathom the distance ranking is that of the rule being on, which is stricter. It never leaves a win out. */
    @Test
    void withoutTheFiftyMoveRuleTheDistanceRankingStillKeepsOnlyWins() {
        Board board = new Board(KQK_CLOCK_98);
        List<Move> moves = legalMoves(board);
        assertTrue(prober(false).rankRootMoves(board, moves));
        assertFalse(moves.isEmpty());
        SyzygyProbe probe = new SyzygyProbe(SyzygyTables.open(fixtures().toString()));
        for (Move move : moves) {
            board.makeMove(move);
            assertEquals(-2, probe.wdl(board), uci(move));
            board.unmakeMove();
        }
    }

    /** The king moves of the losing side have distances 13, 7, 11 and 15 (e4, f3, d3, f4). */
    @Test
    void aLossIsResistedTheLongestWhereTheRuleCanStillSaveIt() {
        Board late = new Board("8/8/8/8/8/4k3/8/Q3K3 b - - 90 80");
        List<Move> moves = legalMoves(late);
        assertTrue(prober(true).rankRootMoves(late, moves));
        assertEquals(Set.of("e3f4"), uci(moves));

        Board early = new Board("8/8/8/8/8/4k3/8/Q3K3 b - - 0 80");
        moves = legalMoves(early);
        assertTrue(prober(true).rankRootMoves(early, moves));
        assertEquals(Set.of("e3e4", "e3f3", "e3d3", "e3f4"), uci(moves), "none can be saved, so all rank alike");
    }

    @Test
    void aBoardKnowsWhetherThePlayHasRepeatedSinceTheLastIrreversibleMove() {
        Board board = new Board("8/8/2Q5/4k3/8/8/8/4K3 b - - 0 1");
        assertTrue(!board.hasRepeated());
        play(board, "e5f5 c6c1 f5e5");
        assertTrue(!board.hasRepeated());
        play(board, "c1c6");
        assertTrue(board.hasRepeated(), "the start position is back");
        play(board, "e5f4");
        assertTrue(board.hasRepeated(), "a repetition earlier in the reversible stretch counts");
        Board pawn = new Board("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1");
        play(pawn, "e1d1 e8d8 d1e1 d8e8");
        assertTrue(pawn.hasRepeated());
        play(pawn, "e2e4");
        assertTrue(!pawn.hasRepeated(), "a pawn move cuts the history");
    }

    private static void play(Board board, String moves) {
        for (String move : moves.split(" ")) {
            board.makeMove(legalMoves(board).stream().filter(m -> uci(m).equals(move)).findFirst().orElseThrow());
        }
    }
}
