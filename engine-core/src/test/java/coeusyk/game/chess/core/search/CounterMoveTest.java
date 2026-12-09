package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The countermove heuristic: the table, the ordering band, the null move rule, the lifetime and the switch. */
class CounterMoveTest {

    private static final String MIDDLEGAME = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";
    private static final int PLY = 3;

    private static int[][] emptyKillers() {
        int[][] killers = new int[128][2];
        for (int[] row : killers) {
            Arrays.fill(row, Move.NONE);
        }
        return killers;
    }

    /** The legal move of {@code board} from one square to another, packed. Fails when there is none. */
    private static int packed(Board board, int from, int to) {
        int[] buffer = new int[256];
        int count = MovesGenerator.generate(board, buffer);
        for (int i = 0; i < count; i++) {
            if (Move.from(buffer[i]) == from && Move.to(buffer[i]) == to) {
                return buffer[i];
            }
        }
        throw new AssertionError("fixture move not found: " + from + " to " + to);
    }

    // ==================== the table ====================

    @Test
    void slotIsColourAwareAndRejectsNoPiece() {
        int whiteKnight = Piece.White | Piece.Knight;
        int blackKnight = Piece.Black | Piece.Knight;
        int f3 = 45;
        assertNotEquals(CounterMoveTable.slot(whiteKnight, f3), CounterMoveTable.slot(blackKnight, f3));
        assertNotEquals(CounterMoveTable.slot(whiteKnight, f3), CounterMoveTable.slot(whiteKnight, f3 + 1));
        assertNotEquals(CounterMoveTable.slot(whiteKnight, f3), CounterMoveTable.slot(Piece.White | Piece.Bishop, f3));
        assertEquals(-1, CounterMoveTable.slot(Piece.None, f3));
        assertEquals(-1, CounterMoveTable.slot(whiteKnight, 64));
        assertTrue(CounterMoveTable.slot(Piece.Black | Piece.King, 63) < CounterMoveTable.SLOTS);
    }

    @Test
    void storeAndGetRoundTripAndNoSlotGivesNothing() {
        CounterMoveTable table = new CounterMoveTable();
        int slot = CounterMoveTable.slot(Piece.Black | Piece.Pawn, 36);
        assertEquals(Move.NONE, table.get(slot));
        table.store(slot, 1234);
        assertEquals(1234, table.get(slot));
        assertEquals(Move.NONE, table.get(CounterMoveTable.slot(Piece.White | Piece.Pawn, 36)));

        // A negative slot is the "no previous move" case: nothing is read and nothing is written.
        CounterMoveTable fresh = new CounterMoveTable();
        fresh.store(-1, 99);
        assertFalse(fresh.hasEntries());
        assertEquals(Move.NONE, fresh.get(-1));
    }

    @Test
    void clearingTheQuietHistoryClearsTheCountermoves() {
        QuietHistory history = new QuietHistory();
        history.counterMoves().store(CounterMoveTable.slot(Piece.White | Piece.Rook, 8), 77);
        assertTrue(history.counterMoves().hasEntries());
        history.clear();
        assertFalse(history.counterMoves().hasEntries());
    }

    // ==================== ordering band ====================

    @Test
    void countermoveIsOrderedAfterTheKillersAndBeforeTheOtherQuiets() {
        Board board = new Board();
        int e2e4 = packed(board, 52, 36);
        int d2d4 = packed(board, 51, 35);
        int g1f3 = packed(board, 62, 45);
        int b1c3 = packed(board, 57, 42);

        int[][] killers = emptyKillers();
        killers[PLY][0] = e2e4;
        killers[PLY][1] = d2d4;

        // The strongest quiet history the table can hold, on a move that is not the countermove.
        QuietHistory history = new QuietHistory();
        int knightRow = QuietHistory.row(Piece.White | Piece.Knight);
        for (int i = 0; i < 200; i++) {
            history.updateRaw(knightRow, 42, QuietHistory.bonus(20));
        }
        assertTrue(history.get(knightRow, 42) > QuietHistory.MAX / 2);

        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        MoveOrderer orderer = new MoveOrderer();
        orderer.orderMoves(board, moves, count, PLY, Move.NONE, killers, history.table(), g1f3);

        assertEquals(e2e4, moves[0], "first killer");
        assertEquals(d2d4, moves[1], "second killer");
        assertEquals(g1f3, moves[2], "countermove, ahead of the other quiets");
        assertEquals(b1c3, moves[3], "the quiet with the highest history comes next");

        int[] scores = orderer.scoringBufferForPly(PLY);
        assertTrue(scores[1] > scores[2], "second killer above countermove");
        assertTrue(scores[2] > scores[3], "countermove above the best history quiet");
        assertEquals(MoveOrderer.COUNTERMOVE_BONUS, scores[2]);
    }

    @Test
    void withoutACountermoveTheOrderIsTheOldOne() {
        Board board = new Board();
        int e2e4 = packed(board, 52, 36);
        int d2d4 = packed(board, 51, 35);
        int g1f3 = packed(board, 62, 45);
        int[][] killers = emptyKillers();
        killers[PLY][0] = e2e4;
        killers[PLY][1] = d2d4;
        QuietHistory history = new QuietHistory();

        int[] withNone = new int[256];
        int[] legacy = new int[256];
        int count = MovesGenerator.generate(board, withNone);
        MovesGenerator.generate(board, legacy);
        MoveOrderer orderer = new MoveOrderer();
        orderer.orderMoves(board, withNone, count, PLY, Move.NONE, killers, history.table(), Move.NONE);
        orderer.orderMoves(board, legacy, count, PLY, Move.NONE, killers, history.table());
        assertTrue(Arrays.equals(withNone, legacy));
        assertNotEquals(g1f3, withNone[2], "with no countermove the knight move holds no special slot");
    }

    @Test
    void captureTtMoveAndKillersKeepTheirPlaceAboveTheCountermove() {
        Board board = new Board("4k3/8/8/3q1r2/4P3/8/8/R3K3 w - - 0 1");
        int exd5 = packed(board, 36, 27);
        int ra2 = packed(board, 56, 48); // the quiet countermove of this test
        int rb1 = packed(board, 56, 57);
        int e5 = packed(board, 36, 28);
        QuietHistory history = new QuietHistory();
        MoveOrderer orderer = new MoveOrderer();

        int captureScore = orderer.scoreMove(board, exd5, PLY, Move.NONE, emptyKillers(), history.table(), Move.NONE);
        // A countermove that is itself a capture still scores as the capture, and a quiet countermove stays below it.
        assertEquals(captureScore, orderer.scoreMove(board, exd5, PLY, Move.NONE, emptyKillers(), history.table(), exd5));
        assertTrue(captureScore > orderer.scoreMove(board, ra2, PLY, Move.NONE, emptyKillers(), history.table(), ra2));

        // The TT move beats the countermove when they are the same move, and a killer does too.
        assertTrue(orderer.scoreMove(board, ra2, PLY, ra2, emptyKillers(), history.table(), ra2)
                > MoveOrderer.COUNTERMOVE_BONUS);
        int[][] killers = emptyKillers();
        killers[PLY][1] = ra2;
        assertTrue(orderer.scoreMove(board, ra2, PLY, Move.NONE, killers, history.table(), ra2)
                > MoveOrderer.COUNTERMOVE_BONUS);

        // Every other quiet is below it.
        assertTrue(orderer.scoreMove(board, rb1, PLY, Move.NONE, emptyKillers(), history.table(), ra2)
                < MoveOrderer.COUNTERMOVE_BONUS);
        assertTrue(orderer.scoreMove(board, e5, PLY, Move.NONE, emptyKillers(), history.table(), ra2)
                < MoveOrderer.COUNTERMOVE_BONUS);
    }

    // ==================== search level behaviour ====================

    /** Records, at each evaluated node, whether the node was reached by a null move and what the searcher says. */
    private static final class NullMoveProbe implements EvaluatorStrategy {
        private final ClassicalEvaluator inner = new ClassicalEvaluator();
        private final boolean[] byNull = new boolean[256];
        private Searcher searcher;
        private int depth;
        int nodesAfterNull;
        int nodesAfterNullWithASlot;

        @Override public int evaluate(Board board) {
            if (depth > 0 && byNull[depth]) {
                nodesAfterNull++;
                if (searcher.counterSlotForTesting(depth) != -1) {
                    nodesAfterNullWithASlot++;
                }
            }
            return inner.evaluate(board);
        }

        @Override public void reset(Board board) { depth = 0; inner.reset(board); }
        @Override public void onMake(Board board, int move, int capturedPiece) {
            byNull[++depth] = false;
            inner.onMake(board, move, capturedPiece);
        }
        @Override public void onUnmake() { depth--; inner.onUnmake(); }
        @Override public void onMakeNull() { byNull[++depth] = true; inner.onMakeNull(); }
        @Override public void onUnmakeNull() { depth--; inner.onUnmakeNull(); }
    }

    @Test
    void aNodeReachedByANullMoveHasNoCountermove() {
        NullMoveProbe probe = new NullMoveProbe();
        Searcher searcher = new Searcher();
        probe.searcher = searcher;
        searcher.setEvaluatorStrategy(probe);
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(MIDDLEGAME);
        board.setSearchMode(true);
        searcher.searchDepth(board, 9);

        assertTrue(probe.nodesAfterNull > 0, "the search must play null moves for this test to mean anything");
        assertEquals(0, probe.nodesAfterNullWithASlot);
    }

    /**
     * Records the slot of the move the parent really made, at make time and from the board after the move, and at each
     * main search node compares it with the slot the searcher holds for that ply. Quiescence nodes keep no slot and are
     * skipped: a node whose entry raised the quiescence node count is one.
     */
    private static final class PreviousMoveProbe implements EvaluatorStrategy {
        private final ClassicalEvaluator inner = new ClassicalEvaluator();
        private final int[] expectedSlot = new int[256];
        private Searcher searcher;
        private int depth;
        private long lastQuiescenceNodes;
        int checked;
        int checkedWithAMove;
        int mismatches;

        @Override public int evaluate(Board board) {
            long quiescenceNodes = searcher.quiescenceNodesForTesting();
            boolean quiescenceNode = quiescenceNodes != lastQuiescenceNodes;
            lastQuiescenceNodes = quiescenceNodes;
            if (depth > 0 && !quiescenceNode) {
                checked++;
                if (expectedSlot[depth] >= 0) {
                    checkedWithAMove++;
                }
                if (searcher.counterSlotForTesting(depth) != expectedSlot[depth]) {
                    mismatches++;
                }
            }
            return inner.evaluate(board);
        }

        @Override public void reset(Board board) { depth = 0; inner.reset(board); }
        @Override public void onMake(Board board, int move, int capturedPiece) {
            // After the move the mover stands on the target square. A promoted pawn is a pawn for the slot.
            int mover = board.getPiece(Move.to(move));
            if (Move.isPromotion(move)) {
                mover = Piece.color(mover) | Piece.Pawn;
            }
            expectedSlot[++depth] = CounterMoveTable.slot(mover, Move.to(move));
            inner.onMake(board, move, capturedPiece);
        }
        @Override public void onUnmake() { depth--; inner.onUnmake(); }
        @Override public void onMakeNull() { expectedSlot[++depth] = -1; inner.onMakeNull(); }
        @Override public void onUnmakeNull() { depth--; inner.onUnmakeNull(); }
    }

    @Test
    void theSlotOfEveryMainSearchNodeIsTheSlotOfTheMoveReallyMadeToReachIt() {
        String[] fens = {
            MIDDLEGAME,
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r4rk1/3qppbp/6p1/2p1n3/2B1P3/2P5/P2Q1PPP/R4RK1 b - - 0 20",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        };
        int checked = 0;
        int checkedWithAMove = 0;
        for (String fen : fens) {
            PreviousMoveProbe probe = new PreviousMoveProbe();
            Searcher searcher = new Searcher();
            probe.searcher = searcher;
            searcher.setEvaluatorStrategy(probe);
            searcher.setTranspositionTableSizeMb(16);
            Board board = new Board(fen);
            board.setSearchMode(true);
            searcher.searchDepth(board, 6);

            assertEquals(0, probe.mismatches, "slot differs from the move really made, " + fen);
            checked += probe.checked;
            checkedWithAMove += probe.checkedWithAMove;
        }
        assertTrue(checked > 1_000, "enough main search nodes were checked: " + checked);
        assertTrue(checkedWithAMove > 1_000, "enough of them followed a real move: " + checkedWithAMove);
    }

    @Test
    void aSearchStoresOnlyQuietRepliesAndTheSwitchTurnsItOff() {
        QuietHistory on = new QuietHistory();
        Searcher searcher = new Searcher();
        searcher.setQuietHistory(on);
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(MIDDLEGAME);
        board.setSearchMode(true);
        searcher.searchDepth(board, 8);

        assertTrue(on.counterMoves().hasEntries());
        for (int slot = 0; slot < CounterMoveTable.SLOTS; slot++) {
            int move = on.counterMoves().get(slot);
            if (move != Move.NONE) {
                assertFalse(Move.isPromotion(move) || Move.isEnPassant(move), "a stored reply is a quiet move");
            }
        }

        QuietHistory off = new QuietHistory();
        Searcher disabled = new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(Feature.COUNTERMOVE));
        disabled.setQuietHistory(off);
        disabled.setTranspositionTableSizeMb(16);
        Board again = new Board(MIDDLEGAME);
        again.setSearchMode(true);
        disabled.searchDepth(again, 8);
        assertFalse(off.counterMoves().hasEntries());
    }

    @Test
    void theTableSurvivesTheSearchAndIsEmptiedByClear() {
        QuietHistory history = new QuietHistory();
        Searcher searcher = new Searcher();
        searcher.setQuietHistory(history);
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(MIDDLEGAME);
        board.setSearchMode(true);
        searcher.searchDepth(board, 7);
        assertTrue(history.counterMoves().hasEntries());
        history.clear();
        assertFalse(history.counterMoves().hasEntries());
    }
}
