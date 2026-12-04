package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;

/** Throwaway probe for #267: prints PV length against depth, fresh and on a warm table. Asserts nothing. */
class PvTruncationProbeTest {
    private static final String[] FENS = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "4k3/8/8/8/8/8/4P3/4K3 w - - 5 39",
        "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "r4rk1/3qppbp/6p1/2p1n3/2B1P3/2P5/P2Q1PPP/R4RK1 b - - 0 20",
        "rnbq1rk1/pp2ppbp/3p1np1/2p5/2PPP3/2N2N2/PP2BPPP/R1BQK2R w KQ - 0 7",
        "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
    };

    @Test
    void probe() {
        for (int depth : new int[] {8, 10}) {
            int freshShort = 0;
            int warmShort = 0;
            for (int i = 0; i < FENS.length; i++) {
                Searcher s = new Searcher();
                s.setTranspositionTableSizeMb(16);
                Board b = new Board(FENS[i]);
                b.setSearchMode(true);
                SearchResult fresh = s.searchDepth(b, depth);
                Board b2 = new Board(FENS[i]);
                b2.setSearchMode(true);
                SearchResult warm = s.searchDepth(b2, depth);
                int fl = fresh.principalVariation() == null ? -1 : fresh.principalVariation().size();
                int wl = warm.principalVariation() == null ? -1 : warm.principalVariation().size();
                if (fl < 2) freshShort++;
                if (wl < 2) warmShort++;
                System.out.println("PVPROBE depth=" + depth + " fen=" + i + " freshPv=" + fl + " warmPv=" + wl
                        + " freshPonder=" + (fresh.ponderMove() != null) + " warmPonder=" + (warm.ponderMove() != null)
                        + " sameBest=" + (fresh.bestMove().startSquare == warm.bestMove().startSquare
                        && fresh.bestMove().targetSquare == warm.bestMove().targetSquare));
            }
            System.out.println("PVPROBE depth=" + depth + " freshWithoutPonder=" + freshShort + " warmWithoutPonder=" + warmShort);
        }
    }
}
