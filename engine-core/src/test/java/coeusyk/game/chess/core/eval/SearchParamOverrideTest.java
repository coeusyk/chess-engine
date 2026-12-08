package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The search constants that {@code --param-overrides} can move (#409). Each key must be accepted only inside its range, must
 * write the field it names, and must change a fixed depth search when moved across its range: a key that does nothing is dead
 * weight in a tuning run and fails here. The production values are pinned so that the defaults cannot drift by accident.
 *
 * <p>The searches are deterministic (one thread, a fresh 16 MB table per search), so node counts compare exactly.
 */
class SearchParamOverrideTest {

    /** The values the search used before these constants became overridable. */
    private static final Map<String, Integer> PRODUCTION = Map.ofEntries(
            Map.entry("RFP_MAX_DEPTH", 6),
            Map.entry("RFP_MARGIN", 80),
            Map.entry("FUTILITY_MARGIN_DEPTH_1", 150),
            Map.entry("FUTILITY_MARGIN_DEPTH_2", 300),
            Map.entry("RAZOR_MARGIN_DEPTH_1", 300),
            Map.entry("RAZOR_MARGIN_DEPTH_2", 600),
            Map.entry("LMP_MAX_DEPTH", 3),
            Map.entry("LMP_COUNT_1", 2),
            Map.entry("LMP_COUNT_2", 3),
            Map.entry("LMP_COUNT_3", 5),
            Map.entry("LMP_IMPROVING_COUNT_1", 5),
            Map.entry("LMP_IMPROVING_COUNT_2", 7),
            Map.entry("LMP_IMPROVING_COUNT_3", 11),
            Map.entry("NULL_MOVE_DEPTH_THRESHOLD", 4),
            Map.entry("LMR_LOG_DIVISOR_X100", 170),
            Map.entry("ASPIRATION_INITIAL_DELTA_CP", 25),
            Map.entry("SINGULAR_DEPTH_THRESHOLD", 8),
            Map.entry("SINGULAR_MARGIN_PER_PLY", 8),
            Map.entry("SINGULAR_EXTENSION_MARGIN", -10),
            Map.entry("DELTA_MARGIN", 200),
            Map.entry("DELTA_MIN_PIECE_COUNT", 6));

    /**
     * Positions where the pruning, reduction and extension features all fire at depth 10: a middlegame with many quiet moves,
     * a tactical one with checks, and a thinner one for delta pruning and the window re-searches.
     */
    private static final List<String> POSITIONS = List.of(
            "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
            "r1bq1rk1/pp3pp1/2n1pn1p/3p4/2PP4/P1N1PN2/1P1B1PPP/R2QK2R w KQ - 0 1",
            "2kr3r/ppp2ppp/2n1bn2/3pp3/3P4/2N1BN2/PPP1QPPP/R4RK1 w - - 0 1",
            "6k1/5p1p/8/8/8/5N2/3Q1P1P/3R2K1 w - - 0 1");
    private static final int DEPTH = 10;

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

    private Path file(String... lines) throws IOException {
        return Files.write(dir.resolve("overrides.txt"), List.of(lines));
    }

    /** What a fixed depth search reports that a search constant can move. */
    private static String tree(String fen) {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        Board board = new Board(fen);
        board.setSearchMode(true);
        SearchResult r = searcher.searchDepth(board, DEPTH);
        return r.nodesVisited() + "/" + r.quiescenceNodes() + "/" + r.leafNodes() + "/" + r.ttHits() + "/"
                + r.betaCutoffs() + " " + r.bestMove().startSquare + "-" + r.bestMove().targetSquare + " " + r.scoreCp();
    }

    private static String trees() {
        return String.join("|", POSITIONS.stream().map(SearchParamOverrideTest::tree).toList());
    }

    static Stream<String> keys() {
        return EvalParams.searchSpecs().stream().map(EvalParams.Spec::key);
    }

    private static EvalParams.Spec spec(String key) {
        return EvalParams.searchSpecs().stream().filter(s -> s.key().equals(key)).findFirst().orElseThrow();
    }

    @Test
    void theProductionValuesAreTheOnesTheSearchAlwaysUsed() {
        assertEquals(PRODUCTION, saved);
        assertTrue(EvalParams.searchValuesOffProduction().isEmpty());
    }

    @Test
    void everyKeyHasAProductionValueInsideItsRange() {
        assertEquals(PRODUCTION.size(), EvalParams.searchSpecs().size());
        for (EvalParams.Spec s : EvalParams.searchSpecs()) {
            int p = PRODUCTION.get(s.key());
            assertTrue(s.min() <= p && p <= s.max(), s.key() + " production value " + p + " is outside its range");
            assertTrue(s.min() < s.max(), s.key());
        }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("keys")
    void aValueOutsideTheRangeIsRefusedAndNamed(String key) throws IOException {
        EvalParams.Spec s = spec(key);
        for (int bad : new int[] {s.min() - 1, s.max() + 1}) {
            Path p = file("TEMPO=" + EvalParams.TEMPO, key + "=" + bad);
            IllegalArgumentException e = assertThrows(IllegalArgumentException.class, () -> EvalParams.loadOverrides(p));
            assertTrue(e.getMessage().contains(key) && e.getMessage().contains(String.valueOf(bad)), e.getMessage());
            assertEquals(saved.get(key), s.get().getAsInt(), "a refused file must change nothing");
        }
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("keys")
    void aKeyWritesTheFieldItNames(String key) throws Exception {
        EvalParams.Spec s = spec(key);
        EvalParams.loadOverrides(file(key + "=" + s.min()));
        assertEquals(s.min(), EvalParams.class.getField(key).getInt(null));
        EvalParams.loadOverrides(file(key + "=" + s.max()));
        assertEquals(s.max(), EvalParams.class.getField(key).getInt(null));
        // A maximum that is also the production value (LMP_MAX_DEPTH) is not off production.
        Map<String, Integer> expectedOff = s.max() == PRODUCTION.get(key) ? Map.of() : Map.of(key, s.max());
        assertEquals(expectedOff, Map.copyOf(EvalParams.searchValuesOffProduction()));
    }

    /**
     * Moving a key from its minimum to its maximum changes the tree on at least one of the positions. A key whose two ends give
     * the same search on all of them does nothing the tuner can see, so it fails, and either the key or the positions are wrong.
     */
    @ParameterizedTest(name = "{0}")
    @MethodSource("keys")
    void movingAKeyAcrossItsRangeChangesTheSearch(String key) throws IOException {
        EvalParams.Spec s = spec(key);
        EvalParams.loadOverrides(file(key + "=" + s.min()));
        String atMin = trees();
        EvalParams.loadOverrides(file(key + "=" + s.max()));
        String atMax = trees();
        assertNotEquals(atMin, atMax, key + " changed no search between " + s.min() + " and " + s.max());
    }

    @Test
    void aSearcherReadsTheValuesOnceWhenItIsBuilt() throws IOException {
        Searcher searcher = new Searcher();
        searcher.setTranspositionTableSizeMb(16);
        EvalParams.loadOverrides(file("RFP_MARGIN=1", "RFP_MAX_DEPTH=12", "DELTA_MARGIN=0"));
        Board board = new Board(POSITIONS.get(0));
        board.setSearchMode(true);
        SearchResult late = searcher.searchDepth(board, DEPTH);
        restore();
        assertEquals(tree(POSITIONS.get(0)).split(" ")[0],
                late.nodesVisited() + "/" + late.quiescenceNodes() + "/" + late.leafNodes() + "/" + late.ttHits() + "/"
                        + late.betaCutoffs());
    }

    @Test
    void theProductionValuesAsAFileLeaveTheSearchUnchanged() throws IOException {
        String before = trees();
        String[] lines = PRODUCTION.entrySet().stream().map(e -> e.getKey() + "=" + e.getValue()).toArray(String[]::new);
        assertEquals(PRODUCTION.size(), EvalParams.loadOverrides(file(lines)).size());
        assertTrue(EvalParams.searchValuesOffProduction().isEmpty());
        assertEquals(before, trees());
    }

    @Test
    void anUnknownOrRepeatedSearchKeyIsRefusedAndNamed() throws IOException {
        IllegalArgumentException unknown = assertThrows(IllegalArgumentException.class,
                () -> EvalParams.loadOverrides(file("RFP_MARGN=90")));
        assertTrue(unknown.getMessage().contains("RFP_MARGN"), unknown.getMessage());
        IllegalArgumentException repeated = assertThrows(IllegalArgumentException.class,
                () -> EvalParams.loadOverrides(file("RFP_MARGIN=90", "RFP_MARGIN=91")));
        assertTrue(repeated.getMessage().contains("RFP_MARGIN"), repeated.getMessage());
        IllegalArgumentException malformed = assertThrows(IllegalArgumentException.class,
                () -> EvalParams.loadOverrides(file("LMP_COUNT_1=two")));
        assertTrue(malformed.getMessage().contains("LMP_COUNT_1"), malformed.getMessage());
        assertFalse(EvalParams.searchValuesOffProduction().containsKey("RFP_MARGIN"));
    }
}
