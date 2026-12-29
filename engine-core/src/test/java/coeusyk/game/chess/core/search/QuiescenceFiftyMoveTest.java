package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The fifty-move rule inside quiescence. A check evasion is the only move quiescence searches that can leave the halfmove
 * clock running, so a node reached by one can follow the 100th half move. Without a test there, a quiet check late in the
 * count was announced as a forced mate, by a capture the rule never allows, and played instead of a winning move.
 */
class QuiescenceFiftyMoveTest {

    private static final int MATE = Searcher.MATE_SCORE;
    private static final int CONTEMPT = 30;

    @Test
    void aDrawingCheckIsNotAnnouncedAsAMate() throws IOException {
        // Qg1+ leaves only quiet replies, so the mate that would follow comes after the 100th half move. Qxd5 wins.
        String fen = "8/8/8/3r2Q1/8/1K6/8/1k6 w - - 98 1";
        NnueNetwork empyrean = NnueNetwork.load(Path.of(System.getProperty("basedir", "."), "..", "networks",
                "empyrean-1", "empyrean-1.nnue"));
        for (EvaluatorStrategy evaluator : List.of(new ClassicalEvaluator(), new NnueEvaluator(empyrean))) {
            assertPlays("g5d5", fen, evaluator);
        }
    }

    /** Qa8+ Rb8 reaches clock 100, so Qxb8 never happens. Qxb2 wins. The network path already played it. */
    @Test
    void aDrawingCheckIsNotAnnouncedAsAMateWithSevenMen() {
        assertPlays("a1b2", "6k1/5ppp/8/8/8/8/1r3PPP/Q5K1 w - - 98 80", new ClassicalEvaluator());
    }

    @Test
    void aMateGivenByAnEvasionOnTheHundredthHalfMoveStillCounts() {
        // After Qc5+ the block Be5 uncovers Black's own rook and mates.
        Board board = new Board("8/8/8/5k1K/8/8/7b/2Q4r w - - 98 80");
        Searcher searcher = new Searcher();
        searcher.setSearchMoves(List.of(move(board, "c1c5")));

        assertEquals(-(MATE - 2), searcher.searchDepth(board, 1).scoreCp());
    }

    @Test
    void checkmateAndStalemateAtClock100KeepTheirScores() {
        assertEquals(-MATE, quiescence("7k/5KQ1/8/8/8/8/8/8 b - - 100 80", 1));
        // Black is a queen down, so a fifty-move draw would carry contempt here. A stalemate does not.
        assertEquals(0, quiescence("k7/2Q5/1K6/8/8/8/8/8 b - - 100 80", 1));
    }

    @Test
    void theDrawCarriesContemptForTheSideToMove() {
        // Two queens against a bare king, out of check and in check: a draw is bad for White and good for Black.
        assertEquals(-CONTEMPT, quiescence("6k1/8/8/8/8/8/8/QQ4K1 w - - 100 80", 1));
        assertEquals(CONTEMPT, quiescence("6k1/8/8/8/8/8/8/QQ4K1 b - - 100 80", 1));
        assertEquals(-CONTEMPT, quiescence("6k1/6r1/8/8/8/8/8/QQ4K1 w - - 100 80", 1));
        assertEquals(CONTEMPT, quiescence("6k1/8/8/8/8/1Q6/8/Q5K1 b - - 100 80", 1));
    }

    @Test
    void theRuleIsTestedBeforeAnyMoveOrStaticEvaluation() {
        // Qxb8 would mate, but the move that reached this node was the 100th half move.
        assertEquals(0, new Searcher().quiescenceForTesting(new Board("Qr4k1/5ppp/8/8/8/8/5PPP/6K1 w - - 100 81"), -MATE, MATE, 2));
        // Past the quiescence depth cap, where the node would otherwise return the static evaluation.
        assertEquals(-CONTEMPT, quiescence("6k1/6r1/8/8/8/8/8/QQ4K1 w - - 100 80", 9));
        // One halfmove earlier the rule does not apply.
        assertTrue(quiescence("6k1/8/8/8/8/8/8/QQ4K1 w - - 99 80", 1) > 500);
    }

    private static int quiescence(String fen, int qPly) {
        Searcher searcher = new Searcher();
        searcher.setContempt(CONTEMPT);
        return searcher.quiescenceForTesting(new Board(fen), -MATE, MATE, qPly);
    }

    /** A full fixed-depth search plays {@code uci} and does not announce the mate in two that the rule forbids. */
    private static void assertPlays(String uci, String fen, EvaluatorStrategy evaluator) {
        Searcher searcher = new Searcher();
        searcher.setEvaluatorStrategy(evaluator);

        SearchResult result = searcher.searchDepth(new Board(fen), 8);

        String label = evaluator.getClass().getSimpleName() + " " + fen;
        assertEquals(uci, uci(result.bestMove()), label);
        assertTrue(result.scoreCp() < MATE - 3, label + " announces " + result.scoreCp());
    }

    private static Move move(Board board, String uci) {
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        for (Move m : moves) {
            if (uci(m).equals(uci)) {
                return m;
            }
        }
        throw new AssertionError("no legal move " + uci);
    }

    private static String uci(Move move) {
        return "" + (char) ('a' + move.startSquare % 8) + (8 - move.startSquare / 8)
                + (char) ('a' + move.targetSquare % 8) + (8 - move.targetSquare / 8);
    }
}
