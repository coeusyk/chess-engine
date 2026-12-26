package coeusyk.game.chess.core.search;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

/**
 * Internal iterative reduction, seen from outside the search: the depth that the table entry of a child records.
 * The root is not reduced and not stored, so one iteration at depth 5 asks its child for depth 4.
 */
class InternalIterativeReductionTest {

    private static final String START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    /** Bb5 gives check, so the child is extended before anything else looks at its depth. */
    private static final String CHECK_AVAILABLE = "rnbqkbnr/ppp1pppp/3p4/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2";
    /** After the quiet Nf3 the halfmove clock is 80: the fifty-move rule could reach a depth 4 score (80 + 4 + 16). */
    private static final String CLOCK_79 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 79 60";
    /** One halfmove earlier it could not. */
    private static final String CLOCK_78 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 78 60";

    private static final int E2 = 52;
    private static final int E4 = 36;
    private static final int F1 = 61;
    private static final int B5 = 25;
    private static final int G1 = 62;
    private static final int F3 = 45;
    private static final int NOT_STORED = -1;

    private static Searcher searcher(SearchSwitches switches, TranspositionTable table) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setSharedTranspositionTable(table);
        return searcher;
    }

    /** One iteration at depth 5, restricted to one root move, and the depth the table then holds for the child. */
    private static int storedChildDepth(Searcher searcher, TranspositionTable table, String fen, int from, int to) {
        Board board = new Board(fen);
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        Move move = moves.stream().filter(m -> m.startSquare == from && m.targetSquare == to).findFirst().orElseThrow();
        searcher.setSearchMoves(List.of(move));
        searcher.iterativeDeepening(board, 5, 5, () -> false, () -> false, null);
        board.makeMove(move);
        long data = table.probeData(board.getZobristHash());
        return data == TranspositionTable.MISS ? NOT_STORED : TranspositionTable.depthOf(data);
    }

    @Test
    void theGateAsksForDepthFourNoTableMoveNoCheckAndNoVerificationSearch() {
        Searcher s = searcher(SearchSwitches.production(), new TranspositionTable(1));
        assertTrue(s.canReduceWithoutTableMove(4, Move.NONE, false, false, 0));
        assertFalse(s.canReduceWithoutTableMove(3, Move.NONE, false, false, 0), "below the minimum depth");
        assertFalse(s.canReduceWithoutTableMove(8, 1, false, false, 0), "a table move orders the node");
        assertFalse(s.canReduceWithoutTableMove(8, Move.NONE, true, false, 0), "in check");
        assertFalse(s.canReduceWithoutTableMove(8, Move.NONE, false, true, 0), "singularity verification");
        assertTrue(s.canReduceWithoutTableMove(4, Move.NONE, false, false, 79));
        assertFalse(s.canReduceWithoutTableMove(4, Move.NONE, false, false, 80), "a depth 4 result is never stored");
        assertFalse(s.canReduceWithoutTableMove(14, Move.NONE, false, false, 70), "nor a depth 14 result at 70");
    }

    @Test
    void aNodeWithoutATableMoveIsSearchedAndStoredOnePlyShallower() {
        TranspositionTable table = new TranspositionTable(4);
        Searcher searcher = searcher(SearchSwitches.production(), table);
        assertEquals(3, storedChildDepth(searcher, table, START, E2, E4));
        // The same node now has a table move, so the next visit searches and records the full depth.
        assertEquals(4, storedChildDepth(searcher, table, START, E2, E4));
    }

    @Test
    void switchedOffTheNodeKeepsItsDepth() {
        TranspositionTable table = new TranspositionTable(4);
        Searcher searcher = searcher(SearchSwitches.withOff(SearchSwitches.Feature.IIR), table);
        assertEquals(4, storedChildDepth(searcher, table, START, E2, E4));
    }

    @Test
    void theCheckExtensionComesFirstAndANodeInCheckIsNotReduced() {
        TranspositionTable table = new TranspositionTable(4);
        Searcher searcher = searcher(SearchSwitches.production(), table);
        assertEquals(5, storedChildDepth(searcher, table, CHECK_AVAILABLE, F1, B5));
    }

    @Test
    void aNodeTheFiftyMoveRuleKeepsOutOfTheTableIsNotReduced() {
        // Not reduced, so not stored, exactly as without the rule. Reduced it would have been stored at depth 3.
        TranspositionTable horizon = new TranspositionTable(4);
        assertEquals(NOT_STORED, storedChildDepth(
                searcher(SearchSwitches.production(), horizon), horizon, CLOCK_79, G1, F3));
        // One halfmove earlier the full depth can be stored, and the node is reduced as anywhere else.
        TranspositionTable before = new TranspositionTable(4);
        assertEquals(3, storedChildDepth(searcher(SearchSwitches.production(), before), before, CLOCK_78, G1, F3));
    }

    /** The first depth that reports a mate, or 0 when none does up to {@code maxDepth}. */
    private static int firstMateDepth(SearchSwitches switches, String fen, int maxDepth) {
        int[] found = {0};
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setTranspositionTableSizeMb(16);
        searcher.iterativeDeepening(new Board(fen), maxDepth, () -> false, () -> false, info -> {
            if (found[0] == 0 && info.completed() && info.scoreCp() >= Searcher.MATE_SCORE - Searcher.MAX_PLY) {
                found[0] = info.depth();
            }
        });
        return found[0];
    }

    /**
     * Every position of the registered mate suite that the search without the rule solves by depth 6. The bound keeps
     * the test short: the suite holds mates in 2 and 3, and a search to depth 8 of its unsolved positions takes minutes.
     */
    @Test
    void aMateIsStillFoundNoLaterThanTheNextIteration() throws IOException {
        List<String> late = new ArrayList<>();
        int solved = 0;
        for (String line : Files.readAllLines(Path.of("src/test/resources/tactical/mate_2_3_50.epd"), StandardCharsets.UTF_8)) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            String[] fields = line.trim().split("\\s+");
            String fen = String.join(" ", fields[0], fields[1], fields[2], fields[3], "0", "1");
            int without = firstMateDepth(SearchSwitches.withOff(SearchSwitches.Feature.IIR), fen, 6);
            if (without == 0) {
                continue;
            }
            solved++;
            int with = firstMateDepth(SearchSwitches.production(), fen, without + 1);
            if (with == 0) {
                late.add(fen + " without the rule at depth " + without);
            }
        }
        assertTrue(solved >= 30, "the suite must exercise the claim, solved " + solved);
        assertEquals(List.of(), late);
    }
}
