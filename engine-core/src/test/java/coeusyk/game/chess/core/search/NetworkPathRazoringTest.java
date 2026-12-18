package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.eval.nnue.TestNetworks;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

/**
 * The network path searches without razoring, Classical keeps it. Razoring's margins were set on Classical's scores,
 * and on mating lines the network scores nodes far below alpha, so razoring pruned the mate
 * (docs/engineering/investigations/2026-12-18-empyrean-1-short-mates-and-pruning.md and
 * 2026-12-19-empyrean-1-razoring-ablation.md). Fixed-depth single-thread searches are deterministic, so the trees are
 * compared exactly, on the position SearchSwitchEffectTest uses.
 */
class NetworkPathRazoringTest {

    private static final String POSITION = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";
    private static final int DEPTH = 8;
    // A fixture at a larger scale than the default one, so that its scores reach razoring's margins in this search.
    private static final NnueNetwork NET = TestNetworks.synthetic(32, 255, 64, 127);

    // King, bishop and knight against king: an ending Classical scores on the network path too.
    private static final String KBNK = "8/5N2/8/8/K3B3/8/5k2/8 w - - 0 1";
    private static final int ENDING_DEPTH = 12;

    private static String tree(SearchSwitches switches, EvaluatorStrategy evaluator) {
        return tree(POSITION, switches, evaluator);
    }

    private static String tree(String fen, SearchSwitches switches, EvaluatorStrategy evaluator) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setTranspositionTableSizeMb(16);
        searcher.setEvaluatorStrategy(evaluator);
        Board board = new Board(fen);
        board.setSearchMode(true);
        SearchResult r = searcher.searchDepth(board, fen.equals(POSITION) ? DEPTH : ENDING_DEPTH);
        return r.nodesVisited() + "/" + r.quiescenceNodes() + "/" + r.leafNodes() + "/" + r.betaCutoffs() + "/"
                + r.ttHits() + " " + r.bestMove().startSquare + "-" + r.bestMove().targetSquare + " " + r.scoreCp();
    }

    @Test
    void theNetworkPathSearchesAsWithRazoringSwitchedOff() {
        assertEquals(tree(SearchSwitches.withOff(Feature.RAZORING), new NnueEvaluator(NET)),
                tree(SearchSwitches.production(), new NnueEvaluator(NET)));
    }

    @Test
    void insideAnEndingClassicalScoresTheNetworkPathSearchesAsClassical() {
        // Classical razors here, so this is not trivially true of a search without razoring.
        assertNotEquals(tree(KBNK, SearchSwitches.withOff(Feature.RAZORING), new ClassicalEvaluator()),
                tree(KBNK, SearchSwitches.production(), new ClassicalEvaluator()));
        assertEquals(tree(KBNK, SearchSwitches.production(), new ClassicalEvaluator()),
                tree(KBNK, SearchSwitches.production(), new NnueEvaluator(NET)));
    }

    @Test
    void classicalStillRazors() {
        assertNotEquals(tree(SearchSwitches.withOff(Feature.RAZORING), new ClassicalEvaluator()),
                tree(SearchSwitches.production(), new ClassicalEvaluator()));
    }
}
