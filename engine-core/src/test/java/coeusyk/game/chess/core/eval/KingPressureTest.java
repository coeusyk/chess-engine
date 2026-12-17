package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Coordinated pressure on the enemy king: attackers beyond the first while a queen is on the board, hits on the squares
 * beside the king, and attacked squares there that only the king defends. The counts per position were taken by hand
 * and agree with the separate feature script of the 2026-12-17 king-pressure study.
 */
class KingPressureTest {

    private static final Pattern LINE = Pattern.compile("king pressure\\s+mg=\\s*([+-]\\d+)\\s+eg=\\s*([+-]\\d+)");

    @Test
    void eachCountHasItsOwnWeight() {
        assertEquals(0, KingSafety.pressure(0, true, 0, 0));
        assertEquals(8, KingSafety.pressure(1, true, 1, 1), "one attacker earns no coordination bonus");
        assertEquals(58, KingSafety.pressure(3, true, 5, 3));
        assertEquals(34, KingSafety.pressure(3, false, 5, 3), "without a queen only the squares count");
    }

    @ParameterizedTest
    @CsvSource({
            "6k1/5ppp/8/8/8/8/5PPP/6K1 w - - 0 1, 0",
            "6k1/5ppp/8/8/8/8/1B3PPP/6K1 w - - 0 1, 8",
            "6k1/5ppp/8/6NQ/8/8/1B3PPP/6K1 w - - 0 1, 58",
            "6k1/5ppp/5n2/6NQ/8/8/1B3PPP/6K1 w - - 0 1, 47",
            "7k/8/8/8/8/8/6Q1/K7 w - - 0 1, 16",
    })
    void countsTheBoardForBothColours(String fen, int expected) {
        assertEquals(expected, middlegamePressure(fen), fen);
        String flipped = EvaluatorTest.colorFlipFen(fen);
        assertEquals(-expected, middlegamePressure(flipped), flipped);
    }

    private static int middlegamePressure(String fen) {
        String breakdown = new Evaluator().explainEval(new Board(fen));
        Matcher m = LINE.matcher(breakdown);
        assertTrue(m.find(), "no king pressure line in:\n" + breakdown);
        assertEquals(0, Integer.parseInt(m.group(2)), "the term has no endgame part");
        return Integer.parseInt(m.group(1));
    }
}
