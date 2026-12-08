package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.EvalParams;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Wiring of the search constants that the override file moves (#409). A moved key must reach the field the search reads for
 * it, and not the field of a sibling: {@code RAZOR_MARGIN_DEPTH_1} against {@code _2}, the {@code LMP_COUNT_*} and
 * {@code LMP_IMPROVING_COUNT_*} entries, the futility pair and the singular trio. A swap between two siblings moves the same
 * kind of number in the wrong place, so two searches cannot tell it from the right wiring. Each key therefore gets an
 * observable of its own: the value of the field it fills (one test sets every key to a different value at once), and the
 * gate or margin the search uses for it, checked at its exact boundary with every sibling at a different value.
 *
 * <p>The same class checks the other half of the contract: a key whose feature is switched off is dead, and the mapping from
 * key to feature that the engine uses to refuse such a key matches what the search really does.
 */
class SearchParamWiringTest {

    @TempDir
    Path dir;

    private Map<String, Integer> saved;

    @BeforeEach
    void remember() {
        saved = new LinkedHashMap<>();
        for (EvalParams.Spec spec : EvalParams.searchSpecs()) {
            saved.put(spec.key(), spec.get().getAsInt());
        }
    }

    @AfterEach
    void restore() {
        for (EvalParams.Spec spec : EvalParams.searchSpecs()) {
            spec.set().accept(saved.get(spec.key()));
        }
    }

    private void set(String... keyValues) throws IOException {
        List<String> lines = new ArrayList<>();
        for (int i = 0; i < keyValues.length; i += 2) {
            lines.add(keyValues[i] + "=" + keyValues[i + 1]);
        }
        EvalParams.loadOverrides(Files.write(dir.resolve("overrides.txt"), lines));
    }

    private static Searcher searcher() {
        Searcher s = new Searcher();
        s.setTranspositionTableSizeMb(16);
        return s;
    }

    @Test
    void everyKeyFillsTheFieldItNamesWhenAllKeysDifferFromEachOther() throws IOException {
        // A different value for every key, taken inside its range, so that no two siblings share a number.
        Map<String, Integer> want = new LinkedHashMap<>();
        int i = 0;
        for (EvalParams.Spec spec : EvalParams.searchSpecs()) {
            int span = spec.max() - spec.min() + 1;
            want.put(spec.key(), spec.min() + (7 * i + 3) % span);
            i++;
        }
        // The siblings that share a range must not share a value, or a swap between them would go unseen.
        List<Integer> lmp = new ArrayList<>();
        want.forEach((k, v) -> {
            if (k.startsWith("LMP_COUNT_") || k.startsWith("LMP_IMPROVING_COUNT_")) {
                lmp.add(v);
            }
        });
        assertEquals(6, new java.util.HashSet<>(lmp).size(), "the six LMP counts must differ: " + lmp);
        List<String> kv = new ArrayList<>();
        want.forEach((k, v) -> {
            kv.add(k);
            kv.add(String.valueOf(v));
        });
        set(kv.toArray(new String[0]));
        assertEquals(want, searcher().searchConstantsForTesting());
    }

    @Test
    void razoringUsesItsOwnMarginAtEachDepth() throws IOException {
        set("RAZOR_MARGIN_DEPTH_1", "111", "RAZOR_MARGIN_DEPTH_2", "222");
        Searcher s = searcher();
        // alpha 0, so the node is razored when staticEval + margin <= 0.
        assertTrue(s.canApplyRazoringForTesting(1, 0, 1, false, false, -111));
        assertFalse(s.canApplyRazoringForTesting(1, 0, 1, false, false, -110));
        assertTrue(s.canApplyRazoringForTesting(2, 0, 1, false, false, -222));
        assertFalse(s.canApplyRazoringForTesting(2, 0, 1, false, false, -221));
    }

    @Test
    void futilityUsesItsOwnMarginAtEachDepth() throws IOException {
        set("FUTILITY_MARGIN_DEPTH_1", "133", "FUTILITY_MARGIN_DEPTH_2", "277");
        Searcher s = searcher();
        assertEquals(133, s.getFutilityMarginForTesting(1));
        assertEquals(277, s.getFutilityMarginForTesting(2));
        assertEquals(0, s.getFutilityMarginForTesting(3));
    }

    @Test
    void lateMovePruningUsesItsOwnCountAtEachDepthAndForImproving() throws IOException {
        set("LMP_COUNT_1", "4", "LMP_COUNT_2", "9", "LMP_COUNT_3", "13",
                "LMP_IMPROVING_COUNT_1", "6", "LMP_IMPROVING_COUNT_2", "10", "LMP_IMPROVING_COUNT_3", "17");
        Searcher s = searcher();
        int[][] counts = {{0, 4, 9, 13}, {0, 6, 10, 17}};
        for (int improving = 0; improving <= 1; improving++) {
            for (int depth = 1; depth <= 3; depth++) {
                int count = counts[improving][depth];
                String where = "depth " + depth + (improving == 1 ? " improving" : " not improving");
                assertFalse(prune(s, depth, count, improving == 1), where + ": the count itself is still searched");
                assertTrue(prune(s, depth, count + 1, improving == 1), where + ": one more is pruned");
            }
        }
    }

    private static boolean prune(Searcher s, int depth, int quietsSeen, boolean improving) {
        return s.canPruneLateQuiet(depth, quietsSeen, improving, false, false, false, false, false, 0, 1, 0, true);
    }

    @Test
    void lateMovePruningStopsAtItsMaxDepth() throws IOException {
        set("LMP_MAX_DEPTH", "2");
        Searcher s = searcher();
        assertTrue(prune(s, 2, 1000, false));
        assertFalse(prune(s, 3, 1000, false), "depth 3 is beyond LMP_MAX_DEPTH");
    }

    @Test
    void reverseFutilityUsesItsMarginAndItsMaxDepth() throws IOException {
        set("RFP_MARGIN", "95", "RFP_MAX_DEPTH", "4");
        Searcher s = searcher();
        Board board = new Board();
        // beta 0: pruned when staticEval - margin >= 0, with one ply less margin when improving (never at depth 1).
        assertTrue(rfp(s, board, 3, false, 3 * 95));
        assertFalse(rfp(s, board, 3, false, 3 * 95 - 1));
        assertTrue(rfp(s, board, 3, true, 2 * 95));
        assertFalse(rfp(s, board, 3, true, 2 * 95 - 1));
        assertTrue(rfp(s, board, 4, false, 4 * 95));
        assertFalse(rfp(s, board, 5, false, 5 * 95 + 500), "depth 5 is beyond RFP_MAX_DEPTH");
    }

    private static boolean rfp(Searcher s, Board board, int depth, boolean improving, int staticEval) {
        return s.canApplyReverseFutility(board, depth, -1, 0, false, false, false, improving, staticEval);
    }

    @Test
    void singularExtensionUsesItsMarginAndItsDepthThreshold() throws IOException {
        set("SINGULAR_MARGIN_PER_PLY", "11", "SINGULAR_EXTENSION_MARGIN", "-33", "SINGULAR_DEPTH_THRESHOLD", "12");
        Searcher s = searcher();
        assertEquals(9 * 11 - 33, s.getSingularMarginForTesting(9));
        int move = Move.of(52, 36, Move.FLAG_EP_TARGET);
        long entry = TranspositionTable.pack(50, move, 12, TTBound.EXACT, (byte) 0);
        assertTrue(s.canAttemptSingularityForTesting(12, entry, false, false));
        assertFalse(s.canAttemptSingularityForTesting(11, entry, false, false));
    }

    @Test
    void lateMoveReductionsUseTheDivisorOfTheKey() throws IOException {
        set("LMR_LOG_DIVISOR_X100", "400");
        Searcher s = searcher();
        for (int[] dm : new int[][] {{10, 20}, {12, 30}, {20, 40}}) {
            int expected = Math.max(1, (int) (1.0 + Math.log(dm[0]) * Math.log(dm[1]) / 4.0));
            assertEquals(expected, s.getLmrReductionForTesting(dm[0], dm[1]));
        }
    }

    @Test
    void nullMoveThresholdAndDeltaPruningConstantsEachHaveTheirOwnEffect() throws IOException {
        String fen = "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24";
        SearchResult production = search(fen);
        assertTrue(production.nullMoveCutoffs() > 0 && production.deltaPruningSkips() > 0);

        // Null move needs the depth of the threshold: at 12 it never runs in a depth 8 search, and delta pruning is untouched.
        set("NULL_MOVE_DEPTH_THRESHOLD", "12");
        SearchResult noNull = search(fen);
        assertEquals(0, noNull.nullMoveCutoffs());
        assertTrue(noNull.deltaPruningSkips() > 0);
        restore();

        // Delta pruning is off above 32 pieces' worth of occupancy, so no capture is skipped, and null move is untouched.
        set("DELTA_MIN_PIECE_COUNT", "32");
        SearchResult noDelta = search(fen);
        assertEquals(0, noDelta.deltaPruningSkips());
        assertTrue(noDelta.nullMoveCutoffs() > 0);
        restore();

        // A zero margin skips at least as many captures as production, and DELTA_MARGIN is not the piece count.
        set("DELTA_MARGIN", "0");
        SearchResult tight = search(fen);
        assertTrue(tight.deltaPruningSkips() > production.deltaPruningSkips(),
                tight.deltaPruningSkips() + " against " + production.deltaPruningSkips());
    }

    private static SearchResult search(String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        return searcher().searchDepth(board, 8);
    }

    // ---- a key whose feature is off is dead, and the engine refuses it --------------------------------------------

    static Stream<String> keys() {
        return EvalParams.searchSpecs().stream().map(EvalParams.Spec::key);
    }

    private static String tree(Searcher s, String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        SearchResult r = s.searchDepth(board, 8);
        return r.nodesVisited() + "/" + r.quiescenceNodes() + "/" + r.leafNodes() + "/" + r.ttHits() + "/" + r.betaCutoffs()
                + " " + r.bestMove().startSquare + "-" + r.bestMove().targetSquare + " " + r.scoreCp();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("keys")
    void aKeyDoesNothingWhileItsFeatureIsOffAndIsMappedToThatFeature(String key) throws IOException {
        SearchSwitches.Feature feature = SearchSwitches.featureOfParameter(key);
        assertNotNull(feature, key + " has no feature in the key to feature mapping");
        EvalParams.Spec spec = EvalParams.searchSpecs().stream().filter(s -> s.key().equals(key)).findFirst().orElseThrow();
        String[] fens = {
                "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
                "r1bq1rk1/pp3pp1/2n1pn1p/3p4/2PP4/P1N1PN2/1P1B1PPP/R2QK2R w KQ - 0 1"};
        set(key, String.valueOf(spec.min()));
        StringBuilder atMin = new StringBuilder();
        for (String fen : fens) {
            atMin.append(tree(new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(feature)), fen)).append('|');
        }
        set(key, String.valueOf(spec.max()));
        StringBuilder atMax = new StringBuilder();
        for (String fen : fens) {
            atMax.append(tree(new Searcher(true, true, true, true, true, true, SearchSwitches.withOff(feature)), fen)).append('|');
        }
        assertEquals(atMin.toString(), atMax.toString(), key + " changed a search with the " + feature.key() + " switch off");
    }

    @Test
    void movedKeysOfASwitchedOffFeatureAreRefusedAndNamedAndOtherKeysPass() {
        SearchSwitches lmpOff = SearchSwitches.withOff(SearchSwitches.Feature.LMP);
        IllegalArgumentException e = assertThrows(IllegalArgumentException.class,
                () -> lmpOff.requireLiveParameters(Map.of("LMP_COUNT_1", 4)));
        assertTrue(e.getMessage().contains("LMP_COUNT_1") && e.getMessage().contains("lmp"), e.getMessage());
        lmpOff.requireLiveParameters(Map.of("RFP_MARGIN", 90));
        SearchSwitches.production().requireLiveParameters(Map.of("LMP_COUNT_1", 4, "RFP_MARGIN", 90));
        lmpOff.requireLiveParameters(Map.of());
    }
}
