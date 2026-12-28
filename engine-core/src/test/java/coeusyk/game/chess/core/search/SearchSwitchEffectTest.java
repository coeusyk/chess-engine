package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import java.util.EnumMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A switch that does nothing must fail. For every ablation key, a fixed-depth search with that feature off visits a
 * different tree than the production search, and the counter that belongs to the feature reads zero where the search
 * keeps one. The searches are deterministic (one thread, fresh transposition table), so the comparison is exact.
 *
 * <p>The positions and depths are the ones where the production search was seen to use the feature: the third position
 * of {@link NodeCountRegressionTest} at depth 8 for all keys but one, and at depth 10 for the singular extension,
 * which needs depth 8 and a table hit to fire. The mate verification runs in few searches and has its own position (#495),
 * which the mate distance bounds share because it has mate scores in its windows.
 */
class SearchSwitchEffectTest {

    private static final String POSITION = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";
    private static final int DEPTH = 8;
    private static final int SINGULAR_DEPTH = 10;
    private static final String MATE_POSITION = "1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34";
    private static final int MATE_DEPTH = 6;

    /** Everything a fixed-depth search reports that a feature switch can move, plus the feature counters. */
    private record Run(SearchResult result, long lmpSkips, long singularApplied, long checkExtensions, long mateVerifications,
                       long lateQuietStaticSkips) {
        String tree() {
            return result.nodesVisited() + "/" + result.quiescenceNodes() + "/" + result.leafNodes() + "/"
                    + result.pvNodeEvals() + "/" + result.cutNodeEvals() + "/" + result.betaCutoffs() + "/"
                    + result.ttHits() + " " + result.bestMove().startSquare + "-" + result.bestMove().targetSquare + " "
                    + result.scoreCp();
        }
    }

    private static Run search(SearchSwitches switches, int depth) {
        return search(switches, POSITION, depth);
    }

    private static Run search(SearchSwitches switches, String position, int depth) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(position);
        board.setSearchMode(true);
        SearchResult result = searcher.searchDepth(board, depth);
        return new Run(result, searcher.lateMovePruningSkipsForTesting(), searcher.singularExtensionsAppliedForTesting(),
                searcher.getCheckExtensionsAppliedForTesting(), searcher.mateVerificationsForTesting(),
                searcher.lateQuietStaticSkipsForTesting());
    }

    @Test
    void everyAblationKeyChangesTheSearch() {
        Run production = search(SearchSwitches.production(), DEPTH);
        Run productionDeep = search(SearchSwitches.production(), SINGULAR_DEPTH);
        Run productionMate = search(SearchSwitches.production(), MATE_POSITION, MATE_DEPTH);
        // The counters the checks below read are non-zero in production, so a zero with the feature off is the switch.
        assertTrue(production.result().nullMoveCutoffs() > 0);
        assertTrue(production.result().lmrApplications() > 0);
        assertTrue(production.result().futilitySkips() > 0);
        assertTrue(production.result().deltaPruningSkips() > 0);
        assertTrue(production.lmpSkips() > 0);
        assertTrue(production.lateQuietStaticSkips() > 0);
        assertTrue(production.checkExtensions() > 0);
        assertTrue(productionDeep.singularApplied() > 0);
        assertTrue(productionMate.mateVerifications() > 0);

        Map<Feature, String> seen = new EnumMap<>(Feature.class);
        for (Feature f : Feature.values()) {
            if (f == Feature.PARTIAL_ROOT) {
                continue;
            }
            boolean deep = f == Feature.SINGULAR;
            // The mate distance bounds act only where a window holds a mate score, as in the mate verification position.
            boolean mate = f == Feature.MATE_VERIFY || f == Feature.MATE_DISTANCE;
            Run base = deep ? productionDeep : mate ? productionMate : production;
            Run off = mate ? search(SearchSwitches.withOff(f), MATE_POSITION, MATE_DEPTH)
                    : search(SearchSwitches.withOff(f), deep ? SINGULAR_DEPTH : DEPTH);

            assertNotEquals(base.tree(), off.tree(), f.key() + " off must change the search");
            seen.put(f, off.tree());

            switch (f) {
                case NMP -> assertEquals(0, off.result().nullMoveCutoffs(), "nmp");
                case LMR -> assertEquals(0, off.result().lmrApplications(), "lmr");
                case FUTILITY -> assertEquals(0, off.result().futilitySkips(), "futility");
                case LMP -> assertEquals(0, off.lmpSkips(), "lmp");
                case LATE_QUIET_STATIC -> assertEquals(0, off.lateQuietStaticSkips(), "late_quiet_static");
                case Q_DELTA -> assertEquals(0, off.result().deltaPruningSkips(), "q_delta");
                case SINGULAR -> assertEquals(0, off.singularApplied(), "singular");
                case CHECK_EXT -> assertEquals(0, off.checkExtensions(), "check_ext");
                case MATE_VERIFY -> assertEquals(0, off.mateVerifications(), "mate_verify");
                default -> { }
            }
        }
        assertEquals(Feature.values().length - 1, seen.size(), "every ablation key was exercised");
    }

    @Test
    void productionSwitchesGiveTheSameTreeAsTheDefaultConstructor() {
        // The default constructor reads the JVM properties; none is set in this test JVM, so both are production.
        Searcher byDefault = new Searcher();
        byDefault.setTranspositionTableSizeMb(16);
        Board board = new Board(POSITION);
        board.setSearchMode(true);
        SearchResult result = byDefault.searchDepth(board, DEPTH);
        Run production = search(SearchSwitches.production(), DEPTH);
        assertEquals(production.result().nodesVisited(), result.nodesVisited());
        assertEquals(production.tree(), new Run(result, 0, 0, 0, 0, 0).tree());
        // The same node count NodeCountRegressionTest pins for this position. Late quiet pruning on the static value moved
        // it from 9579, which -Dvex.off=late_quiet_static still gives.
        assertEquals(7813, result.nodesVisited());
    }

    @Test
    void theOlderPropertySpellingsSwitchTheSameFeaturesAsTheList() {
        java.util.Properties spelled = new java.util.Properties();
        spelled.setProperty("vex.rfp", "off");
        spelled.setProperty("vex.lmp", "off");
        java.util.Properties listed = new java.util.Properties();
        listed.setProperty("vex.off", "rfp,lmp");
        assertEquals(search(SearchSwitches.parse(spelled), DEPTH).tree(), search(SearchSwitches.parse(listed), DEPTH).tree());
    }

    @Test
    void twoFeaturesOffIsNotTheSameSearchAsEitherAlone() {
        String razoringAlone = search(SearchSwitches.withOff(Feature.RAZORING), DEPTH).tree();
        String futilityAlone = search(SearchSwitches.withOff(Feature.FUTILITY), DEPTH).tree();
        String both = search(SearchSwitches.withOff(Feature.RAZORING, Feature.FUTILITY), DEPTH).tree();
        assertNotEquals(razoringAlone, both);
        assertNotEquals(futilityAlone, both);
    }
}
