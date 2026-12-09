package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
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
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The override file is how parameters are moved during tuning, so it must fail closed (a mistyped key can never play as
 * the baseline) and every evaluation key it accepts must change a static score (issue #409). The per key test is the
 * proof of application that needs no game. The two contempt keys are search parameters and are only checked for being
 * written.
 */
class EvalParamsOverrideTest {

    /**
     * Positions chosen so that every evaluation key can change at least one score: castled kings with and without shield
     * pawns, opposite side castling, open and half open files near a king, a knight, bishop, rook and queen aimed at a king,
     * a hanging piece, a piece attacked by a pawn, and a white passed pawn on every rank from the second to the seventh with
     * enough material left that both the middlegame and the endgame weights are non zero.
     */
    private static final String[] FENS = {
            "2kr3r/ppp2ppp/2n1bn2/3pp3/3P4/2N1BN2/PPP1QPPP/R4RK1 w - - 0 1",
            "r1bq1rk1/pp3pp1/2n1pn1p/3p4/2PP4/P1N1PN2/1P1B1PPP/R2QK2R w KQ - 0 1",
            "6k1/5p1p/8/8/8/5N2/3Q1P1P/3R2K1 w - - 0 1",
            "r4rk1/1ppq1ppp/p1n1bn2/4p3/4P3/2NPBN1P/PPP1QPP1/R4RK1 b - - 0 1",
            "2r3k1/5ppp/8/3n4/2P1P3/8/5PPP/2R3K1 b - - 0 1",
            "r2q3k/5P2/4P3/3P4/2P5/1P6/P7/R2Q2K1 w - - 0 1",
            "r4rk1/ppp2ppp/8/3Nn3/3P4/4B3/PPP2PPP/R2QR1K1 w - - 0 1",
            "5rk1/pp3ppp/8/2b5/8/1B6/PP3PPP/R3R1K1 w - - 0 1",
            // King attack positions from games, where open files, minor piece and rook attacks and pawn attacks on pieces occur.
            "r1bqkb1r/ppp2Np1/2n4p/3np3/2BP4/8/PPP2PPP/RNBQK2R b KQkq - 0 7",
            "r1bq1b1r/ppp3p1/2n1k2p/3np3/2BP4/2N2Q2/PPP2PPP/R1B1K2R b KQ - 3 9",
            "rnb2rk1/1p1n1ppp/p3p3/2qpP3/8/2N2N2/PPP1QPPP/2KR1B1R w - - 0 11",
            "rnb2rk1/1pqn1ppp/p3p3/3pP3/8/2N2NP1/PPP1QP1P/2KR1B1R w - - 1 12",
            "r1b2rk1/2qn1ppp/p1n1p3/1p1pP3/8/2N2NP1/PPP1QPBP/2KRR3 w - b6 0 14",
            // The king safety terms of the two sides are subtracted from each other, so a key only moves a score where the sides
            // differ. Here only White has a king on an open file (no pawn of either colour on the f file) and only White attacks
            // the Black king zone, with a knight and a rook.
            "1k1rq3/ppp5/3N4/8/8/8/PP4PP/2R1Q1K1 w - - 0 1",
            // A knight in the corner, attacked by a pawn, with a single safe retreat square, and queens for a nonzero phase.
            "q6k/8/8/8/7p/8/6p1/Q3K2N w - - 0 1",
            // White has a doubled pawn on the c file and three isolated pawns, Black one isolated pawn and none doubled, so the
            // isolated and doubled pawn keys move this score. The rooks leave both the middlegame and the endgame weight non zero.
            "r5k1/1p3p1p/6p1/8/8/2P5/P1P2PPP/R5K1 w - - 0 1",
    };

    @TempDir
    Path dir;

    private Map<String, Integer> saved;

    @BeforeEach
    void remember() {
        saved = new LinkedHashMap<>();
        for (EvalParams.Spec spec : EvalParams.specs()) {
            saved.put(spec.key(), spec.get().getAsInt());
        }
    }

    @AfterEach
    void restore() {
        for (EvalParams.Spec spec : EvalParams.specs()) {
            spec.set().accept(saved.get(spec.key()));
        }
    }

    private Path file(String... lines) throws IOException {
        return Files.write(dir.resolve("overrides.txt"), Arrays.asList(lines));
    }

    private static int[] scores() {
        int[] out = new int[FENS.length];
        for (int i = 0; i < FENS.length; i++) {
            out[i] = new Evaluator().evaluate(new Board(FENS[i]));
        }
        return out;
    }

    private IllegalArgumentException rejected(String... lines) throws IOException {
        Path p = file(lines);
        IllegalArgumentException e = assertThrows(IllegalArgumentException.class, () -> EvalParams.loadOverrides(p));
        assertEquals((int) saved.get("SHIELD_RANK2"), EvalParams.SHIELD_RANK2, "a rejected file must change nothing");
        return e;
    }

    @Test
    void anUnknownKeyIsRejectedAndNamed() throws IOException {
        IllegalArgumentException e = rejected("SHIELD_RANK_2=40");
        assertTrue(e.getMessage().contains("SHIELD_RANK_2"), e.getMessage());
        assertTrue(e.getMessage().contains("line 1"), e.getMessage());
    }

    @Test
    void aNonIntegerValueIsRejectedAndNamed() throws IOException {
        IllegalArgumentException e = rejected("# comment", "", "TEMPO=abc");
        assertTrue(e.getMessage().contains("TEMPO") && e.getMessage().contains("abc"), e.getMessage());
        assertTrue(e.getMessage().contains("line 3"), e.getMessage());
    }

    @Test
    void aLineWithoutAnEqualsSignIsRejected() throws IOException {
        IllegalArgumentException e = rejected("TEMPO 30");
        assertTrue(e.getMessage().contains("TEMPO 30"), e.getMessage());
    }

    @Test
    void anOutOfRangeValueIsRejectedAndNamedOnBothSides() throws IOException {
        IllegalArgumentException high = rejected("OPPOSITE_FLANK_SHIELD_SCALE=101");
        assertTrue(high.getMessage().contains("OPPOSITE_FLANK_SHIELD_SCALE") && high.getMessage().contains("101"), high.getMessage());
        IllegalArgumentException low = rejected("SHIELD_RANK2=-1001");
        assertTrue(low.getMessage().contains("SHIELD_RANK2"), low.getMessage());
        IllegalArgumentException contempt = rejected("CONTEMPT_VALUE=40000");
        assertTrue(contempt.getMessage().contains("CONTEMPT_VALUE"), contempt.getMessage());
    }

    @Test
    void aRepeatedKeyIsRejected() throws IOException {
        IllegalArgumentException e = rejected("TEMPO=20", "TEMPO=25");
        assertTrue(e.getMessage().contains("TEMPO") && e.getMessage().contains("more than once"), e.getMessage());
    }

    @Test
    void aBadFileAppliesNothingEvenWhenAnEarlierLineIsValid() throws IOException {
        int tempo = EvalParams.TEMPO;
        Path p = file("TEMPO=" + (tempo + 3), "NOT_A_KEY=1");
        assertThrows(IllegalArgumentException.class, () -> EvalParams.loadOverrides(p));
        assertEquals(tempo, EvalParams.TEMPO);
    }

    @Test
    void aValidFileAppliesItsValuesAndReportsThem() throws IOException {
        Path p = file("# tuned values", "", "TEMPO = 21", "SHIELD_RANK2=15", "PASSED_EG_3=40");
        Map<String, Integer> applied = EvalParams.loadOverrides(p);
        assertEquals(Map.of("TEMPO", 21, "SHIELD_RANK2", 15, "PASSED_EG_3", 40), applied);
        assertEquals(21, EvalParams.TEMPO);
        assertEquals(15, EvalParams.SHIELD_RANK2);
        assertEquals(40, EvalParams.PASSED_PAWN_RANK_BONUS_EG[3]);
    }

    @Test
    void anEmptyFileChangesNothing() throws IOException {
        int[] before = scores();
        assertTrue(EvalParams.loadOverrides(file("# nothing")).isEmpty());
        assertArrayEquals(before, scores());
    }

    @Test
    void theProductionValuesAsAFileLeaveEveryScoreUnchanged() throws IOException {
        int[] before = scores();
        List<String> lines = new ArrayList<>();
        saved.forEach((k, v) -> lines.add(k + "=" + v));
        EvalParams.loadOverrides(file(lines.toArray(new String[0])));
        assertArrayEquals(before, scores());
    }

    static Stream<String> keys() {
        return EvalParams.specs().stream().map(EvalParams.Spec::key);
    }

    /**
     * The value of the public field a key names, read without the spec's own getter: a getter and setter swapped
     * together between two specs would otherwise pass every test here.
     */
    private static int namedField(String key) throws ReflectiveOperationException {
        if (key.startsWith("PASSED_")) {
            int rank = Integer.parseInt(key.substring(key.lastIndexOf('_') + 1));
            return (key.startsWith("PASSED_MG_")
                    ? EvalParams.PASSED_PAWN_RANK_BONUS_MG : EvalParams.PASSED_PAWN_RANK_BONUS_EG)[rank];
        }
        return EvalParams.class.getField(key).getInt(null);
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("keys")
    void aKeyWritesTheFieldItNames(String key) throws Exception {
        EvalParams.Spec spec = EvalParams.specs().stream().filter(s -> s.key().equals(key)).findFirst().orElseThrow();
        EvalParams.loadOverrides(file(key + "=" + spec.min()));
        assertEquals(spec.min(), namedField(key));
        EvalParams.loadOverrides(file(key + "=" + spec.max()));
        assertEquals(spec.max(), namedField(key));
    }

    /**
     * Moving a key across its range must change a score, which is the proof that the override reaches the evaluator. A key that
     * moves nothing is dead weight in a tuning run, so this fails it. Three values are compared (minimum, production, maximum)
     * because some keys are read through an absolute value ({@code PIECE_ATTACKED_BY_PAWN_MG}), for which the minimum and the
     * maximum give the same score. The two contempt keys do not enter the static evaluation, so for them the test only proves the
     * value is applied; their effect on a search is a search property and is covered where contempt is tested.
     */
    @ParameterizedTest(name = "{0}")
    @MethodSource("keys")
    void movingAKeyAcrossItsRangeChangesAScore(String key) throws IOException {
        EvalParams.Spec spec = EvalParams.specs().stream().filter(s -> s.key().equals(key)).findFirst().orElseThrow();
        EvalParams.loadOverrides(file(key + "=" + spec.min()));
        assertEquals(spec.min(), spec.get().getAsInt(), "the minimum was not applied");
        int[] atMin = scores();
        EvalParams.loadOverrides(file(key + "=" + spec.max()));
        assertEquals(spec.max(), spec.get().getAsInt(), "the maximum was not applied");
        int[] atMax = scores();
        EvalParams.loadOverrides(file(key + "=" + saved.get(key)));
        int[] atProduction = scores();
        if (key.startsWith("CONTEMPT_")) {
            return;
        }
        assertFalse(Arrays.equals(atMin, atMax) && Arrays.equals(atMax, atProduction),
                key + " changed no static score on any of the " + FENS.length + " positions");
        assertNotEquals(spec.min(), spec.max());
    }
}
