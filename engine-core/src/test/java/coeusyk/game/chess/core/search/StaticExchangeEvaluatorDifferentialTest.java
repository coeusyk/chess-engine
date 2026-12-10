package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.bitboard.AttackTables;
import coeusyk.game.chess.core.bitboard.MagicBitboards;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import java.util.function.ToIntFunction;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The direct bitboard {@link StaticExchangeEvaluator} must return exactly the value of the make/unmake evaluator it
 * replaced ({@link ReferenceStaticExchangeEvaluator}, a verbatim copy), for every entry point the engine and the
 * tests use, and must leave the board untouched.
 *
 * <p>Coverage per position: every legal move (quiet moves included, they must all be 0), every pseudo-legal capture
 * (legal or not, en passant and all four promotions), the {@code Move} object overload, and the three square based
 * entry points on all 64 squares. On a sample of positions an additional "stress" set is compared: every pairing of
 * an own piece with an enemy-occupied square, whatever the geometry, which also covers king captures and the
 * {@link IllegalStateException} the board raises when a king is gone. A thrown exception counts as an outcome and
 * has to be the same class.
 *
 * <p>The size of the random-game part is set with {@code -Dsee.diff.games=N} (games per start position, default 10) and {@code see.diff.plies}, {@code see.diff.squareEvery} and
 * {@code see.diff.stressEvery}; {@code -Dsee.diff.noStress=true} leaves out the stress set.
 */
class StaticExchangeEvaluatorDifferentialTest {

    private static final int THREW_ISE = Integer.MIN_VALUE;
    private static final int THREW_OTHER = Integer.MIN_VALUE + 1;

    /** Constructed cases: batteries, pins, king captures, en passant, promotions during and after the exchange. */
    private static final String[] CONSTRUCTED = {
        // X-ray batteries on a file, a rank and diagonals, queen behind rook or bishop.
        "3r2k1/3r4/8/3p4/8/8/3R4/3R2K1 w - - 0 1",
        "5k2/8/8/8/r2p2RR/8/8/6K1 w - - 0 1",
        "7k/8/2b5/3p4/8/5B2/6Q1/6K1 w - - 0 1",
        "3q2k1/8/8/3n4/8/8/3R4/3QK3 w - - 0 1",
        "3q2k1/3r4/8/3n4/8/8/3R4/3QK3 w - - 0 1",
        "2r3k1/8/8/2p5/8/2R5/2Q5/2R1K3 w - - 0 1",
        "6k1/1b6/8/3p4/8/5B2/6B1/Q3K3 w - - 0 1",
        "4k3/8/5b2/4p3/3B4/2Q5/1B6/4K3 w - - 0 1",
        "r2q1rk1/pp3ppp/2n1bn2/2bpp3/8/2NP1NP1/PPP1PPBP/R1BQ1RK1 w - - 0 8",
        "1k1r3q/1ppn3p/p4b2/4p3/8/P2N2P1/1PP1R1BP/2K1Q3 w - - 0 1",
        // Pawn recaptures.
        "4k3/8/2p1p3/3n4/4P3/8/8/4K3 w - - 0 1",
        "4k3/8/2p1p3/3n4/2P1P3/8/8/4K3 w - - 0 1",
        "4k3/2p1p3/8/3n4/2B1P3/8/8/4K3 w - - 0 1",
        "4k3/8/8/p1p1p1p1/1P1P1P1P/8/8/4K3 w - - 0 1",
        // King as the last attacker into a defended and into an undefended square.
        "3rk3/8/8/3p4/4K3/8/8/8 w - - 0 1",
        "4k3/8/8/3p4/4K3/8/8/8 w - - 0 1",
        "4k3/8/8/3n4/4K3/8/8/8 b - - 0 1",
        "4k3/8/3b4/4p3/3K4/8/8/8 w - - 0 1",
        "4k3/8/8/3pp3/3KP3/8/8/8 w - - 0 1",
        "r3k3/8/8/8/8/8/3p4/R1BQ1K2 b - - 0 1",
        "4k3/8/8/8/8/2n5/1q6/K1R5 w - - 0 1",
        "4k3/8/8/8/8/2n5/1q6/K7 w - - 0 1",
        "7k/6pp/8/8/8/8/6PP/R5RK w - - 0 1",
        "7k/8/8/8/8/8/6pp/R5RK w - - 0 1",
        // Pinned attackers (absolute pins on every line) and attackers that must answer a check.
        "4k3/8/8/8/1b2p3/8/3N4/4K3 w - - 0 1",
        "4k3/8/8/8/1b2p3/5P2/3N4/4K3 w - - 0 1",
        "4k3/4r3/8/3p4/8/2N1B3/8/4RK2 w - - 0 1",
        "4k3/4r3/8/4p3/4N3/8/8/4RK2 w - - 0 1",
        "4k3/4q3/8/4p3/8/3B4/4R3/4K3 w - - 0 1",
        "6k1/8/8/8/q2p2PK/8/8/8 w - - 0 1",
        "4k3/8/8/8/8/8/1p6/b1K5 w - - 0 1",
        "r3k3/8/8/8/8/8/8/R3K2r w Q - 0 1",
        "4k3/8/8/8/8/3q4/4PB2/4K3 w - - 0 1",
        "4k3/4r3/8/8/8/8/3P4/3rK3 w - - 0 1",
        "4k3/8/8/b7/1P6/2N5/3B4/4K3 b - - 0 1",
        "4k3/5r2/8/3N4/8/8/8/4K1R1 b - - 0 1",
        "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3",
        "rnb1kbnr/pppp1ppp/8/4p3/4P2q/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
        "4k3/4n3/8/5p2/8/8/2B5/4R1K1 w - - 0 1",
        "4kr2/4n3/8/5p2/8/8/2B5/4R1K1 w - - 0 1",
        "4k3/8/8/8/8/8/7p/4K2R b - - 0 1",
        "4k3/8/8/8/8/8/6p1/4K2R b - - 0 1",
        // En passant, including pins that make it illegal and recaptures of the capturing pawn.
        "4k3/8/8/2KPp1r1/8/8/8/8 w - e6 0 1",
        "8/8/8/K2pP2r/8/8/8/4k3 w - d6 0 1",
        "7b/8/8/3pP3/8/8/1K6/4k3 w - d6 0 1",
        "8/8/8/2k5/3Pp3/8/8/4K3 b - d3 0 1",
        "rnbqkbnr/ppp1pppp/8/8/3pP3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 3",
        "rnbqkbnr/pppp1ppp/8/3Pp3/8/8/PPP1PPPP/RNBQKBNR w KQkq e6 0 3",
        "4k3/8/8/1pP5/8/8/8/4K3 w - b6 0 1",
        "4k3/8/r1p5/3Pp3/8/8/8/R3K3 w - e6 0 1",
        "4k3/8/3p4/2PpP3/8/8/8/4K3 w - d6 0 1",
        "8/8/8/8/k2Pp2R/8/8/4K3 b - d3 0 1",
        "4k3/8/8/8/3pP3/2N5/8/4K3 b - e3 0 1",
        // Promotion captures, promotion on recapture, and the initial move promoting.
        "q1r1k3/1P6/8/8/8/8/8/4K3 w - - 0 1",
        "1r2k3/p7/8/8/8/8/8/1R2K3 w - - 0 1",
        "1r2k3/p7/8/8/8/1R6/8/1R2K3 w - - 0 1",
        "4k3/8/8/8/8/8/p7/1RK5 b - - 0 1",
        "4k3/8/8/8/8/8/p7/1R1K4 b - - 0 1",
        "4k3/8/8/8/8/8/pp6/RR1K4 b - - 0 1",
        "rn2k3/1P6/8/8/8/8/8/4K3 w - - 0 1",
        "rnbqkbnr/pP2pppp/8/8/8/8/P1PPPPPP/RNBQKBNR w KQkq - 0 1",
        "1n2k3/P1P5/8/8/8/8/8/4K3 w - - 0 1",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
        "7k/8/8/8/8/8/6pp/R5RK w - - 0 1",
        "r3r1k1/2p2ppp/p1p1bn2/8/1q2P3/2NPQN2/PPP3PP/R4RK1 b - - 2 24",
        // Traced by hand, one for each rule counted by ExchangeClassifier.
        // Rxb8 axb8=Q Qxb8: a pawn promotes during the exchange (the second line without the final recapture).
        "1N1qk3/P7/8/8/1r6/8/8/4K3 b - - 0 1",
        "1N2k3/P7/8/8/1r6/8/8/4K3 b - - 0 1",
        // Nxd5: the bishop on c4 is pinned to Kc1 by Rc8 and cannot recapture, and it is the blocker in front of
        // Qb3. In the second position Rd1 takes after the bishop is skipped.
        "2r3k1/8/1n6/3P4/2B5/1Q6/8/2K5 b - - 0 1",
        "2r3k1/8/1n6/3P4/2B5/1Q6/8/2KR4 b - - 0 1",
        // exd6 en passant: the captured pawn on d5 is what blocks Rd1, so it has to leave the occupancy.
        "4k3/8/8/3pP3/8/8/6K1/3r4 w - d6 0 1",
        // Nxd5: the white king is the only attacker and d5 is defended by Rd8, so the king capture is skipped.
        "3rk3/8/1n6/3P4/4K3/8/8/8 b - - 0 1",
    };

    /** The perft suite start positions. */
    private static final String[] PERFT = {
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
        "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
        "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
        "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    };

    /** A copy of {@code BenchRunner.BENCH_FENS} (engine-uci, not visible from this module). */
    private static final String[] BENCH = {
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
    };

    private static final class Tally {
        long positions;
        long legalMoves;
        long pseudoCaptures;
        long moveObjects;
        long stressPairs;
        long squareOccupation;
        long captureGain;
        long nonZero;
        long negative;
        long exceptions;
        /** Pseudo-legal captures whose line was replayed and classified, and how many of them reached each rule. */
        long classified;
        long classifierThrew;
        final long[] rule = new long[ExchangeClassifier.NAMES.length];
        String rules() {
            StringBuilder sb = new StringBuilder("classified=" + classified + " classifierThrew=" + classifierThrew);
            for (int i = 0; i < rule.length; i++) {
                sb.append(' ').append(ExchangeClassifier.NAMES[i]).append('=').append(rule[i]);
            }
            return sb.toString();
        }
        long calls() {
            return legalMoves + pseudoCaptures + moveObjects + stressPairs + squareOccupation + captureGain;
        }
        @Override
        public String toString() {
            return "positions=" + positions + " legalMoves=" + legalMoves + " pseudoCaptures=" + pseudoCaptures
                    + " moveObjects=" + moveObjects + " stressPairs=" + stressPairs
                    + " squareOccupation=" + squareOccupation + " captureGain=" + captureGain
                    + " calls=" + calls() + " nonZero=" + nonZero + " negative=" + negative
                    + " bothThrew=" + exceptions;
        }
    }

    /** The board under test, its position, and its state before any evaluation. */
    private static final class Subject {
        Board board;
        final String fen;
        long[] state;

        Subject(Board board, String fen) {
            this.fen = fen;
            this.board = board;
            this.state = snapshot(board);
        }
    }

    private final StaticExchangeEvaluator actual = new StaticExchangeEvaluator();
    private final ReferenceStaticExchangeEvaluator reference = new ReferenceStaticExchangeEvaluator();
    private final ExchangeClassifier classifier = new ExchangeClassifier();

    // ==================== Tests ====================

    @Test
    void fixedPositionsAreEqualOnEveryEntryPoint() {
        Tally tally = new Tally();
        List<String> unreachable = new ArrayList<>();
        for (String[] corpus : new String[][] {CONSTRUCTED, PERFT, BENCH}) {
            for (String fen : corpus) {
                Board board = new Board(fen);
                int idle = board.getActiveColor() == Piece.White ? Piece.Black : Piece.White;
                if (board.isColorKingInCheck(idle)) {
                    unreachable.add(fen); // the side that just moved left its king attacked
                    continue;
                }
                comparePosition(fen, tally, true, true);
            }
        }
        assertTrue(unreachable.isEmpty(), "unreachable positions in the corpus: " + unreachable);
        System.out.println("SEE differential, fixed positions: " + tally);
        System.out.println("SEE differential, fixed positions, rules reached: " + tally.rules());
        assertMinimum(tally, "fixed positions", 1, 1, 1, 1, 1, 1, 1, 1, 1, 1);
        assertTrue(tally.nonZero > 200, "the corpus should contain many exchanges with a non-zero value: " + tally);
        assertTrue(tally.negative > 50, "the corpus should contain many losing captures: " + tally);
    }

    @Test
    void randomGamesAreEqualOnEveryEntryPoint() {
        int gamesPerStart = Integer.getInteger("see.diff.games", 10);
        int maxPlies = Integer.getInteger("see.diff.plies", 80);
        int squareEvery = Integer.getInteger("see.diff.squareEvery", 4);
        int stressEvery = Integer.getInteger("see.diff.stressEvery", 12);
        List<String> starts = new ArrayList<>();
        starts.addAll(Arrays.asList(CONSTRUCTED));
        starts.addAll(Arrays.asList(PERFT));
        starts.addAll(Arrays.asList(BENCH));
        Random random = new Random(400L);
        Tally tally = new Tally();
        long games = 0;
        int[] buffer = new int[256];
        for (String start : starts) {
            for (int game = 0; game < gamesPerStart; game++) {
                Board board;
                try {
                    board = new Board(start);
                } catch (RuntimeException invalid) {
                    throw new AssertionError("bad start FEN " + start, invalid);
                }
                int idle = board.getActiveColor() == Piece.White ? Piece.Black : Piece.White;
                if (board.isColorKingInCheck(idle)) {
                    break; // not a reachable position: the side that just moved left its king attacked
                }
                games++;
                for (int ply = 0; ply < maxPlies; ply++) {
                    String fen = board.toFen();
                    try {
                        board = comparePosition(board, fen, tally, ply % squareEvery == 0, ply % stressEvery == 0);
                    } catch (IllegalStateException e) {
                        throw new AssertionError("start " + start + " ply " + ply + " position " + fen, e);
                    }
                    int count = MovesGenerator.generate(board, buffer);
                    if (count == 0) {
                        break;
                    }
                    board.makeMove(chooseMove(board, buffer, count, random));
                }
            }
        }
        System.out.println("SEE differential, random games=" + games + ": " + tally);
        System.out.println("SEE differential, random games, rules reached: " + tally.rules());
        if (gamesPerStart >= 10 && maxPlies >= 80) {
            // The default run: each rule has to be reached by many compared calls, not only by the fixed positions.
            assertMinimum(tally, "random games", 30, 20, 50, 1_000, 1_500, 1_000, 100, 5, 500, 50);
        }
        assertTrue(tally.pseudoCaptures > 1_000, "the games should exercise many captures: " + tally);
        assertTrue(tally.nonZero > 500, "the games should exercise many non-zero exchanges: " + tally);
    }

    // ==================== Comparison ====================

    /** The minimum number of compared captures that must reach each rule, in the order of ExchangeClassifier.NAMES. */
    private static void assertMinimum(Tally tally, String where, long... minimum) {
        for (int i = 0; i < minimum.length; i++) {
            assertTrue(tally.rule[i] >= minimum[i], where + ": rule " + ExchangeClassifier.NAMES[i] + " reached "
                    + tally.rule[i] + " times, at least " + minimum[i] + " expected. " + tally.rules());
        }
    }

    private void comparePosition(String fen, Tally tally, boolean squares, boolean stress) {
        comparePosition(new Board(fen), fen, tally, squares, stress);
    }

    /** Returns the board to continue with, which is a rebuilt one if the reference threw and left moves on it. */
    private Board comparePosition(Board board, String fen, Tally tally, boolean squares, boolean stress) {
        Subject subject = new Subject(board, fen);
        tally.positions++;
        int active = board.getActiveColor();

        int[] buffer = new int[256];
        int legal = MovesGenerator.generate(board, buffer);
        for (int i = 0; i < legal; i++) {
            int move = buffer[i];
            same(subject, tally, "legal " + describe(move), b -> actual.evaluate(b, move),
                    b -> reference.evaluate(b, move));
            tally.legalMoves++;
        }

        int[] pseudo = new int[512];
        int pseudoCount = pseudoLegalCaptures(board, pseudo);
        for (int i = 0; i < pseudoCount; i++) {
            int move = pseudo[i];
            int expected = same(subject, tally, "pseudo-legal " + describe(move), b -> actual.evaluate(b, move),
                    b -> reference.evaluate(b, move));
            tally.pseudoCaptures++;
            classify(subject, tally, move, expected);
        }

        // The reference leaves moves on the board when it throws, and `same` then swaps in a rebuilt board.
        for (Move move : new MovesGenerator(subject.board).getActiveMoves(active)) {
            same(subject, tally, "Move object " + move.startSquare + "->" + move.targetSquare + " " + move.reaction,
                    b -> actual.evaluate(b, move), b -> reference.evaluate(b, move));
            tally.moveObjects++;
        }

        if (squares) {
            for (int sq = 0; sq < 64; sq++) {
                int square = sq;
                same(subject, tally, "evaluateSquareOccupation " + sq, b -> actual.evaluateSquareOccupation(b, square),
                        b -> reference.evaluateSquareOccupation(b, square));
                tally.squareOccupation++;
                for (int color : new int[] {Piece.White, Piece.Black}) {
                    same(subject, tally, "captureGainFor " + sq + " color " + color,
                            b -> actual.captureGainFor(b, square, color), b -> reference.captureGainFor(b, square, color));
                    tally.captureGain++;
                }
            }
        }

        if (stress && !Boolean.getBoolean("see.diff.noStress")) {
            int[] pairs = new int[2048];
            int pairCount = stressPairs(subject.board, pairs);
            for (int i = 0; i < pairCount; i++) {
                int move = pairs[i];
                same(subject, tally, "stress " + describe(move), b -> actual.evaluate(b, move),
                        b -> reference.evaluate(b, move));
                tally.stressPairs++;
            }
        }
        return subject.board;
    }

    /**
     * Runs both evaluators on the same position. The new one first, because the old one leaves moves on the board
     * if it throws; in that case the board is rebuilt from the FEN.
     */
    /**
     * Replays the line of a capture with make and unmake, checks its value against the reference, and counts which
     * rules it reached.
     */
    private void classify(Subject subject, Tally tally, int move, int expected) {
        int flags = classifier.classify(subject.board, move);
        assertArrayEquals(subject.state, snapshot(subject.board),
                "the classifier changed the board: " + describe(move) + " in " + subject.fen);
        tally.classified++;
        boolean referenceThrew = expected == THREW_ISE || expected == THREW_OTHER;
        assertEquals(referenceThrew, classifier.threw,
                "the replay and the reference disagree on throwing for " + describe(move) + " in " + subject.fen);
        if (classifier.threw) {
            tally.classifierThrew++;
            return;
        }
        assertEquals(expected, classifier.value,
                "the replayed line has another value for " + describe(move) + " in " + subject.fen);
        for (int i = 0; i < tally.rule.length; i++) {
            if ((flags & (1 << i)) != 0) {
                tally.rule[i]++;
            }
        }
    }

    private int same(Subject subject, Tally tally, String what, ToIntFunction<Board> newCall,
                     ToIntFunction<Board> oldCall) {
        int actualValue = outcome(newCall, subject.board);
        assertArrayEquals(subject.state, snapshot(subject.board),
                "the evaluator changed the board: " + what + " in " + subject.fen);
        int expected = outcome(oldCall, subject.board);
        if (expected == THREW_ISE || expected == THREW_OTHER) {
            // A legal move never throws. A pseudo-legal king capture of a defended piece can, once the king is
            // recaptured and a further attacker of the first side is tried; the search only ever plays legal moves.
            assertTrue(what.startsWith("stress") || what.startsWith("pseudo-legal") || what.startsWith("captureGainFor")
                            || what.startsWith("evaluateSquareOccupation"),
                    "the reference threw for " + what + " in " + subject.fen);
            subject.board = new Board(subject.fen);
            tally.exceptions++;
        } else {
            assertArrayEquals(subject.state, snapshot(subject.board),
                    "the reference changed the board: " + what + " in " + subject.fen);
            if (expected != 0) {
                tally.nonZero++;
            }
            if (expected < 0) {
                tally.negative++;
            }
        }
        assertEquals(expected, actualValue, "SEE differs for " + what + " in " + subject.fen);
        return expected;
    }

    private static int outcome(ToIntFunction<Board> call, Board board) {
        try {
            return call.applyAsInt(board);
        } catch (IllegalStateException e) {
            return THREW_ISE;
        } catch (RuntimeException e) {
            return THREW_OTHER;
        }
    }

    private static long[] snapshot(Board b) {
        return new long[] {
            b.getZobristHash(), b.getWhitePawns(), b.getWhiteKnights(), b.getWhiteBishops(), b.getWhiteRooks(),
            b.getWhiteQueens(), b.getWhiteKing(), b.getBlackPawns(), b.getBlackKnights(), b.getBlackBishops(),
            b.getBlackRooks(), b.getBlackQueens(), b.getBlackKing(), b.getAllOccupancy(), b.getActiveColor(),
            b.getEpTargetSquare()
        };
    }

    private static String describe(int move) {
        return Move.from(move) + "->" + Move.to(move) + " flag " + Move.flag(move);
    }

    // ==================== Move sets ====================

    private static int chooseMove(Board board, int[] moves, int count, Random random) {
        // Prefer captures so the games reach positions with exchanges.
        if (random.nextInt(100) < 60) {
            int captures = 0;
            int[] picked = new int[count];
            for (int i = 0; i < count; i++) {
                if (Move.isEnPassant(moves[i]) || board.getPiece(Move.to(moves[i])) != Piece.None) {
                    picked[captures++] = moves[i];
                }
            }
            if (captures > 0) {
                return picked[random.nextInt(captures)];
            }
        }
        return moves[random.nextInt(count)];
    }

    /** Every capture of the side to move by geometry alone, legal or not. */
    private static int pseudoLegalCaptures(Board board, int[] dest) {
        boolean white = board.getActiveColor() == Piece.White;
        long own = white ? board.getWhiteOccupancy() : board.getBlackOccupancy();
        long enemy = white ? board.getBlackOccupancy() : board.getWhiteOccupancy();
        long occupancy = board.getAllOccupancy();
        int ep = board.getEpTargetSquare();
        int count = 0;
        for (long pieces = own; pieces != 0; pieces &= pieces - 1) {
            int from = Long.numberOfTrailingZeros(pieces);
            int type = Piece.type(board.getPiece(from));
            long targets;
            switch (type) {
                case Piece.Pawn -> {
                    targets = 0;
                    int row = from / 8;
                    int col = from % 8;
                    int toRow = white ? row - 1 : row + 1;
                    if (toRow >= 0 && toRow < 8) {
                        for (int dc = -1; dc <= 1; dc += 2) {
                            int toCol = col + dc;
                            if (toCol >= 0 && toCol < 8) {
                                targets |= 1L << (toRow * 8 + toCol);
                            }
                        }
                    }
                    long captures = targets & enemy;
                    for (; captures != 0; captures &= captures - 1) {
                        int to = Long.numberOfTrailingZeros(captures);
                        if (to < 8 || to >= 56) {
                            for (int flag : new int[] {Move.FLAG_PROMO_Q, Move.FLAG_PROMO_R, Move.FLAG_PROMO_B,
                                    Move.FLAG_PROMO_N}) {
                                dest[count++] = Move.of(from, to, flag);
                            }
                        } else {
                            dest[count++] = Move.of(from, to, Move.FLAG_NORMAL);
                        }
                    }
                    if (ep >= 0 && (targets & (1L << ep)) != 0 && (occupancy & (1L << ep)) == 0) {
                        dest[count++] = Move.of(from, ep, Move.FLAG_EN_PASSANT);
                    }
                    continue;
                }
                case Piece.Knight -> targets = AttackTables.KNIGHT_ATTACKS[from];
                case Piece.Bishop -> targets = MagicBitboards.getBishopAttacks(from, occupancy);
                case Piece.Rook -> targets = MagicBitboards.getRookAttacks(from, occupancy);
                case Piece.Queen -> targets = MagicBitboards.getQueenAttacks(from, occupancy);
                default -> targets = AttackTables.KING_ATTACKS[from];
            }
            for (long captures = targets & enemy; captures != 0; captures &= captures - 1) {
                dest[count++] = Move.of(from, Long.numberOfTrailingZeros(captures), Move.FLAG_NORMAL);
            }
        }
        return count;
    }

    /** Every own piece paired with every enemy-occupied square, whatever the geometry. */
    private static int stressPairs(Board board, int[] dest) {
        boolean white = board.getActiveColor() == Piece.White;
        long own = white ? board.getWhiteOccupancy() : board.getBlackOccupancy();
        long enemy = white ? board.getBlackOccupancy() : board.getWhiteOccupancy();
        int count = 0;
        for (long pieces = own; pieces != 0; pieces &= pieces - 1) {
            int from = Long.numberOfTrailingZeros(pieces);
            boolean pawn = Piece.type(board.getPiece(from)) == Piece.Pawn;
            for (long targets = enemy; targets != 0; targets &= targets - 1) {
                int to = Long.numberOfTrailingZeros(targets);
                dest[count++] = Move.of(from, to, Move.FLAG_NORMAL);
                if (pawn && (to < 8 || to >= 56)) {
                    for (int flag : new int[] {Move.FLAG_PROMO_Q, Move.FLAG_PROMO_R, Move.FLAG_PROMO_B,
                            Move.FLAG_PROMO_N}) {
                        dest[count++] = Move.of(from, to, flag);
                    }
                }
            }
        }
        return count;
    }
}
