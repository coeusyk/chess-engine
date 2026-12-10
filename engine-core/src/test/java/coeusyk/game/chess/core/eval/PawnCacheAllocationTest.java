package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The pawn-cache miss path must not allocate: it used to build three int[2] arrays per miss. The test evaluates
 * many distinct pawn structures against an emptied table (so most evaluations miss) and counts the bytes the
 * thread allocates.
 */
class PawnCacheAllocationTest {

    static List<Board> positions() {
        Random rng = new Random(464L);
        List<Board> boards = new ArrayList<>();
        int[] moves = new int[256];
        for (int game = 0; game < 60; game++) {
            Board board = new Board();
            board.setSearchMode(true);
            for (int ply = 0; ply < 80; ply++) {
                int count = coeusyk.game.chess.core.movegen.MovesGenerator.generate(board, moves);
                if (count == 0) break;
                board.makeMove(moves[rng.nextInt(count)]);
                if (ply % 4 == 0) {
                    Board copy = new Board(board.toFen());
                    boards.add(copy);
                }
            }
        }
        return boards;
    }

    /** Bytes allocated by the evaluating thread over one pass of mostly missing evaluations. */
    static long bytesAllocatedOnMissPath(Evaluator evaluator, List<Board> boards) {
        com.sun.management.ThreadMXBean mx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        long id = Thread.currentThread().getId();
        long sink = 0;
        for (int i = 0; i < 3; i++) {
            for (Board b : boards) sink += evaluator.evaluate(b);   // warm up
        }
        evaluator.setPawnHashSizeMb(1);                              // empties the table (allocates, outside the window)
        evaluator.enablePawnHashStats();
        mx.getThreadAllocatedBytes(id);                              // first call allocates its own bookkeeping
        long probe = mx.getThreadAllocatedBytes(id);
        long overhead = mx.getThreadAllocatedBytes(id) - probe;      // cost of one measurement call
        long before = mx.getThreadAllocatedBytes(id);
        for (int i = 0, n = boards.size(); i < n; i++) sink += evaluator.evaluate(boards.get(i));   // no iterator
        long after = mx.getThreadAllocatedBytes(id);
        if (sink == 42) System.out.print("");                       // keep the loop observable
        return after - before - overhead;
    }

    @Test
    void evaluationAllocatesNothingOnPawnCacheMisses() {
        List<Board> boards = positions();
        Evaluator evaluator = new Evaluator();
        long bytes = bytesAllocatedOnMissPath(evaluator, boards);
        assertTrue(evaluator.getPawnHashMisses() > 100, "the pass must exercise the miss path");
        assertEquals(0L, bytes, "evaluate() allocated " + bytes + " bytes over " + boards.size() + " positions, "
            + evaluator.getPawnHashMisses() + " pawn cache misses");
    }
}
