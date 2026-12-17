package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.notation.SanConverter;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/**
 * Shipped-default soundness probe for #477, section (c). Diagnostic only: it asserts nothing and is not meant for
 * develop. For every bench position and depths 3 to 5 it compares the root of the shipped search ({@code new
 * Searcher()}, production switches, cold table) with pure alpha-beta (move ordering on, every switch off), and scores
 * the shipped move under pure alpha-beta with the root restricted to that move. Output goes to
 * {@code target/probe-477-shipped-default.tsv}. Run with {@code -Dtest=ShippedDefaultSoundnessProbe}.
 */
class ShippedDefaultSoundnessProbe {

    private static final String[] FENS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "4k3/8/8/8/8/8/4P3/4K3 w - - 5 39",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbqkbnr/p1pppppp/8/1p6/2PP4/8/PP2PPPP/RNBQKBNR b KQkq c3 0 2",
            "r1bq1r1k/1pp1n1pp/1p1p4/4p2b/2B1P3/P1N1NP2/1PP3PP/R1BQ1RK1 w - - 2 14",
            "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
            "r1bb4/3n1k2/p3p3/1p1pPp2/1Pp5/2P2N1B/P4PPP/4RK2 w - - 2 21",
            "r1bq1rk1/ppp1nppp/4n3/3p3Q/3P4/1BP1B3/PP1N2PP/R4RK1 w - - 1 16",
            "6k1/3r4/2R5/P5pp/3b4/6P1/5PK1/8 w - - 1 45",
            "r1bq1rk1/pp2ppbp/2np1np1/8/3NP3/2N1BP2/PPPQ2PP/R4RK1 b - - 0 10",
            "8/p7/1p2k1p1/2p5/2P1b3/1P3P2/P2K4/8 b - - 0 38",
            "8/8/6k1/8/5P2/4K1P1/8/8 b - - 0 65",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r1bq1r1k/b1p1npp1/p2p3p/1p6/3PP3/1B2NN2/PP3PPP/R2Q1RK1 w - - 1 16",
            "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
            "r3k2r/pb3p2/5npp/n2p4/1p1PPB2/6P1/P2N1PBP/R3K2R b KQkq - 0 13",
            "rr6/2pq2pk/p2p1pnp/8/2QBPP2/1P6/P5PP/4RRK1 b - - 2 25",
            "r1bqkb1r/ppp2ppp/4pn2/3p4/2PP4/8/PP2PPPP/RNBQKBNR w KQkq d6 0 5",
            "2r3k1/4qpp1/3p3p/B1pP4/P1P1p1b1/1P4Pp/3Q1P1P/R3R1K1 w - - 0 28",
            "r4rk1/3qppbp/6p1/2p1n3/2B1P3/2P5/P2Q1PPP/R4RK1 b - - 0 20",
            "1rr3k1/4ppb1/2q1bnpp/3p4/2pP4/2P1BNNP/PP3PPK/2QRR3 b - - 6 26",
            "r3r1k1/6pp/bq2p3/p1pn4/Pn1N4/1B3P2/1PP2QBP/3RR1K1 w - - 0 24",
            "r2r4/8/k2N4/6B1/p7/P5P1/4K2P/1R6 w - - 4 46",
            "8/3b2kp/4p1p1/1p1n4/1P6/3NB3/6PP/6K1 b - - 0 34",
            "r3k2r/4npp1/1pq1p2p/p6b/PpP1PP1P/7N/2P1QP2/R1B2RK1 b kq - 0 18",
            "8/8/k7/1p6/2p5/2P1K3/8/8 b - - 0 67",
            "8/6b1/p1p4p/2P5/P1B2P1k/8/2K3P1/8 b - - 0 58",
            "6k1/4pp1p/3p2p1/P1pPb3/R7/1r2P1PP/3B1P2/6K1 w - - 0 40",
            "r4k2/pb2bp1r/2n1p2p/1pq3p1/3B1N2/2NQP1PP/PPP2PK1/R4R2 b - - 1 25",
            "3r2k1/1p3ppp/2pq4/p1n5/P6P/1P6/1PB2QP1/1K2R3 w - - 0 28",
            // #477 position (Black to move after 3.Nc3)
            "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 2 3"
    };

    private static Searcher pure() {
        return new Searcher(true, false, false, false, false, false,
                SearchSwitches.withOff(SearchSwitches.Feature.values()));
    }

    @Test
    void probe() throws IOException {
        Path out = Path.of("target", "probe-477-shipped-default.tsv");
        Files.createDirectories(out.getParent());
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(out))) {
            w.println("pos\tdepth\tshipped_move\tshipped_score\tpure_move\tpure_score\tpure_score_of_shipped_move\tscore_gap\tmove_loss");
            for (int i = 0; i < FENS.length; i++) {
                for (int depth = 3; depth <= 5; depth++) {
                    SearchResult shipped = new Searcher().searchDepth(new Board(FENS[i]), depth);
                    SearchResult best = pure().searchDepth(new Board(FENS[i]), depth);
                    Searcher restricted = pure();
                    restricted.setSearchMoves(List.of(shipped.bestMove()));
                    SearchResult ofShipped = restricted.searchDepth(new Board(FENS[i]), depth);
                    w.printf("%d\t%d\t%s\t%d\t%s\t%d\t%d\t%d\t%d%n", i + 1, depth,
                            SanConverter.toUci(shipped.bestMove()), shipped.scoreCp(),
                            SanConverter.toUci(best.bestMove()), best.scoreCp(), ofShipped.scoreCp(),
                            shipped.scoreCp() - best.scoreCp(), best.scoreCp() - ofShipped.scoreCp());
                    w.flush();
                }
            }
        }
    }
}
