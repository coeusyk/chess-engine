package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A node on the principal variation must not return an exact table score from inside its window, because it then writes no
 * line below itself and the printed variation stops there (#267, item 2). The case that shows it is a second search of the
 * same position on a table the first search filled: the first search stores exact entries along its own line, and the second
 * one met them at the PV nodes and ended its variation after the first move, with no ponder move.
 *
 * <p>The searches are deterministic: one thread, a 16 MB table, no clock.
 */
class PvNodeTtCutoffTest {

    private static final int DEPTH = 6;
    private static final List<String> POSITIONS = List.of(
            "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
            "r1bq1rk1/pp3pp1/2n1pn1p/3p4/2PP4/P1N1PN2/1P1B1PPP/R2QK2R w KQ - 0 1",
            "2kr3r/ppp2ppp/2n1bn2/3pp3/3P4/2N1BN2/PPP1QPPP/R4RK1 w - - 0 1",
            "r4rk1/1ppq1ppp/p1n1bn2/4p3/4P3/2NPBN1P/PPP1QPP1/R4RK1 b - - 0 1",
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");

    private static SearchResult search(Searcher searcher, String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        return searcher.searchDepth(board, DEPTH);
    }

    @Test
    void aSecondSearchOnAFilledTableStillPrintsALongVariation() {
        List<String> cutShort = new ArrayList<>();
        for (String fen : POSITIONS) {
            Searcher searcher = new Searcher();
            searcher.setTranspositionTableSizeMb(16);
            SearchResult first = search(searcher, fen);
            SearchResult second = search(searcher, fen);

            assertTrue(first.principalVariation().size() >= 2, "the cold search is the reference: " + fen);
            List<Move> pv = second.principalVariation();
            // The warm variation may differ from the cold one by a move, but a PV cut to two moves is still a cut.
            if (pv.size() < 2 || pv.size() < first.principalVariation().size() - 1) {
                cutShort.add(pv.size() + " move(s) after " + first.principalVariation().size() + " cold at " + fen);
                continue;
            }
            assertNotNull(second.ponderMove(), fen);
            // Move has no equals, so the squares are compared.
            assertEquals(second.bestMove().startSquare, pv.get(0).startSquare, "the variation starts with the best move: " + fen);
            assertEquals(second.bestMove().targetSquare, pv.get(0).targetSquare, "the variation starts with the best move: " + fen);
        }
        assertTrue(cutShort.isEmpty(), "warm table PVs cut short: " + cutShort);
    }
}
