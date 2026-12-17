package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.eval.MopUp;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Parity between the production evaluator and the tuner's copy of it (#274). The production
 * {@link Evaluator} is the reference. Both are compared as static scores from White's point of view with
 * the tuner running on the parameters extracted from the live evaluator. Positions are fixed and seeded,
 * so a failure names the same FEN on every run.
 */
class CoreTunerParityTest {
    static final String[] HAND_PICKED = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            // Pawns on the a and h files, adjacent-file pairs for the connected-pawn count (#213).
            "4k3/8/8/8/8/P6P/PP4PP/4K3 w - - 0 1",
            "4k3/pp4pp/p6p/8/8/8/8/4K3 b - - 0 1",
            "4k3/8/8/8/P6p/P6p/8/4K3 w - - 0 1",
            // Kings on opposite flanks.
            "6k1/5ppp/8/8/8/8/PPP5/1K4R1 w - - 0 1",
            "1k4r1/ppp5/8/8/8/8/5PPP/6K1 b - - 0 1",
            "r4rk1/ppp2ppp/8/8/8/8/PPP2PPP/2KR3R w - - 0 1",
            // Rook behind a passed pawn, on and off the pawn's file.
            "3rk3/8/8/4P3/8/8/8/4RK2 w - - 0 1",
            "3rk3/8/8/3P4/8/8/8/4RK2 w - - 0 1",
            "4k3/4r3/8/8/4p3/8/8/3RK3 b - - 0 1",
    };

    static List<String> seededPositions(int count, long seed) {
        Random rnd = new Random(seed);
        List<String> out = new ArrayList<>();
        while (out.size() < count) {
            Board b = new Board();
            int plies = 8 + rnd.nextInt(110);
            boolean ok = true;
            for (int i = 0; i < plies; i++) {
                List<Move> ms = new ArrayList<>(new MovesGenerator(b).getActiveMoves(b.getActiveColor()));
                if (ms.isEmpty() || b.isFiftyMoveRuleDraw()) { ok = false; break; }
                b.makeMove(ms.get(rnd.nextInt(ms.size())));
            }
            if (ok && !b.isActiveColorInCheck()) out.add(b.toFen());
        }
        return out;
    }

    static int coreWhitePov(Evaluator evaluator, String fen) {
        Board board = new Board(fen);
        int score = evaluator.evaluate(board);
        return Piece.isWhite(board.getActiveColor()) ? score : -score;
    }

    static int tunerWhitePov(double[] params, String fen) {
        return TunerEvaluator.evaluateStatic(new Board(fen), params);
    }



    /** Game phase as the evaluator computes it: knight and bishop 1, rook 2, queen 4, capped at 24. */
    static int phaseOf(Board b) {
        int phase = Long.bitCount(b.getWhiteKnights() | b.getBlackKnights() | b.getWhiteBishops() | b.getBlackBishops())
                + 2 * Long.bitCount(b.getWhiteRooks() | b.getBlackRooks())
                + 4 * Long.bitCount(b.getWhiteQueens() | b.getBlackQueens());
        return Math.min(24, phase);
    }

    /** True where the production evaluator adds a mop-up term. Before #411 the tuner left it out, so those positions were skipped. */
    static boolean mopUpActive(Board b) {
        return MopUp.evaluate(b, phaseOf(b)) != 0;
    }

    /** Random legal placements of the listed piece letters (white lower-case counts mirrored for black). */
    static List<String> placements(String pieces, int count, long seed) {
        Random rnd = new Random(seed);
        List<String> out = new ArrayList<>();
        int guard = 0;
        while (out.size() < count && guard++ < count * 200) {
            char[] grid = new char[64];
            java.util.Arrays.fill(grid, '.');
            put(grid, rnd, 'K'); put(grid, rnd, 'k');
            for (char c : pieces.toCharArray()) {
                int n = 1 + rnd.nextInt(c == 'p' ? 6 : 2);
                for (int i = 0; i < n; i++) { put(grid, rnd, c == 'p' ? 'P' : Character.toUpperCase(c)); put(grid, rnd, c == 'p' ? 'p' : c); }
            }
            StringBuilder fen = new StringBuilder();
            for (int r = 0; r < 8; r++) {
                int empty = 0;
                for (int f = 0; f < 8; f++) {
                    char c = grid[r * 8 + f];
                    if (c == '.') empty++; else { if (empty > 0) { fen.append(empty); empty = 0; } fen.append(c); }
                }
                if (empty > 0) fen.append(empty);
                if (r < 7) fen.append('/');
            }
            fen.append(rnd.nextBoolean() ? " w" : " b").append(" - - 0 1");
            String f = fen.toString();
            if (Board.isLegalFen(f)) out.add(f);
        }
        return out;
    }

    private static void put(char[] grid, Random rnd, char piece) {
        for (int tries = 0; tries < 50; tries++) {
            int sq = rnd.nextInt(64);
            boolean pawn = piece == 'P' || piece == 'p';
            if (pawn && (sq < 8 || sq >= 56)) continue;
            if (grid[sq] == '.') { grid[sq] = piece; return; }
        }
    }

    /** Compares both evaluators on every position and fails with the first differing FEN and the count. */
    private static void assertParity(List<String> fens, String label, int minCompared) {
        double[] params = EvalParams.extractFromCurrentEval();
        Evaluator evaluator = new Evaluator();
        var comparedPositions = new HashSet<String>();
        int differing = 0;
        String first = null;
        for (String fen : fens) {
            String[] fields = fen.split(" ", 5);
            String position = String.join(" ", fields[0], fields[1], fields[2], fields[3]);
            if (!comparedPositions.add(position)) continue;
            int core = coreWhitePov(evaluator, fen);
            int tuner = tunerWhitePov(params, fen);
            if (core != tuner) {
                differing++;
                if (first == null) first = "core=" + core + " tuner=" + tuner + " " + fen;
            }
        }
        int compared = comparedPositions.size();
        assertTrue(compared >= minCompared, label + ": only " + compared + " of " + fens.size()
                + " positions were compared, at least " + minCompared + " are needed for the check to mean anything");
        assertEquals(0, differing, label + ": " + differing + " of " + compared + " positions differ, first: " + first);
    }

    /** Random legal placements with a fixed set of pieces per side ({@code white} upper case, {@code black} lower case, kings added). */
    static List<String> lopsided(String white, String black, int count, long seed) {
        Random rnd = new Random(seed);
        List<String> out = new ArrayList<>();
        int guard = 0;
        while (out.size() < count && guard++ < count * 200) {
            char[] grid = new char[64];
            java.util.Arrays.fill(grid, '.');
            put(grid, rnd, 'K'); put(grid, rnd, 'k');
            for (char c : white.toCharArray()) put(grid, rnd, c);
            for (char c : black.toCharArray()) put(grid, rnd, c);
            StringBuilder fen = new StringBuilder();
            for (int r = 0; r < 8; r++) {
                int empty = 0;
                for (int f = 0; f < 8; f++) {
                    char c = grid[r * 8 + f];
                    if (c == '.') empty++; else { if (empty > 0) { fen.append(empty); empty = 0; } fen.append(c); }
                }
                if (empty > 0) fen.append(empty);
                if (r < 7) fen.append('/');
            }
            fen.append(rnd.nextBoolean() ? " w" : " b").append(" - - 0 1");
            String f = fen.toString();
            if (Board.isLegalFen(f)) out.add(f);
        }
        return out;
    }

    /** Positions where the mop-up term of the production evaluator is active, on both colours and with pawns. */
    static List<String> mopUpPositions() {
        List<String> positions = new ArrayList<>(List.of(
                "8/8/8/4k3/8/8/8/R3K3 w - - 0 1",
                "8/8/8/4k3/8/8/8/R3K3 b - - 0 1",
                "4k3/8/8/8/8/8/8/Q3K3 w - - 0 1",
                "r3k3/8/8/8/8/8/8/4K3 b - - 0 1",
                "q3k3/8/8/8/8/8/5p2/4K3 w - - 0 1",
                "8/8/8/3k4/8/2B5/2B5/4K3 w - - 0 1",
                "6k1/8/8/8/8/8/PPP5/1K1R4 w - - 0 1"));
        positions.addAll(lopsided("R", "", 60, 411));
        positions.addAll(lopsided("Q", "", 60, 412));
        positions.addAll(lopsided("RR", "p", 60, 413));
        positions.addAll(lopsided("BB", "", 40, 414));
        positions.addAll(lopsided("", "q", 60, 415));
        positions.addAll(lopsided("P", "rr", 60, 416));
        positions.addAll(lopsided("N", "bbp", 40, 417));
        return positions;
    }

    /**
     * PIECE_ATTACKED_BY_PAWN_MG is a signed score the same way in both evaluators. The core once read it through
     * Math.abs, so a positive override still penalised the side with a pawn-attacked piece in the core while the
     * tuner rewarded it. Every value in the parameter's range must give the same score in both, and the score must
     * move monotonically with the value.
     */
    @Test
    void pawnAttackedPieceTermMatchesAcrossTheWholeParameterRange() {
        String fen = "1b4k1/3Q3p/p3p1p1/1Np2pq1/P7/2P1P1nP/1P6/5N1K w - - 68 35";
        List<String> fens = new ArrayList<>(List.of(HAND_PICKED));
        fens.add(fen);
        fens.addAll(seededPositions(40, 20261209L));
        int old = coeusyk.game.chess.core.eval.EvalParams.PIECE_ATTACKED_BY_PAWN_MG;
        try {
            int first = 0;
            int previous = Integer.MIN_VALUE;
            for (int value : new int[]{-60, -20, -1, 0, 1, 20}) {
                coeusyk.game.chess.core.eval.EvalParams.PIECE_ATTACKED_BY_PAWN_MG = value;
                assertParity(fens, "PIECE_ATTACKED_BY_PAWN_MG=" + value, 20);
                int score = coreWhitePov(new Evaluator(), fen);
                // White holds the pawn-attacked piece in this position, so a larger value never lowers White's score.
                assertTrue(score >= previous,
                        "the score must not fall as PIECE_ATTACKED_BY_PAWN_MG rises, got " + score + " after " + previous + " at " + value);
                if (previous == Integer.MIN_VALUE) first = score;
                previous = score;
            }
            assertTrue(previous > first, "the term did not move the score of " + fen + " (" + first + " to " + previous + ")");
        } finally {
            coeusyk.game.chess.core.eval.EvalParams.PIECE_ATTACKED_BY_PAWN_MG = old;
        }
    }

    /** Passed pawns blocked by an enemy piece, own piece, king or nothing, for both colours, plus a blocked pawn that is not passed. */
    @Test
    void blockedPassedPawnsMatchTheProductionEvaluator() {
        List<String> fens = new ArrayList<>(List.of(
                "4k3/8/4n3/4P3/8/8/8/4K3 w - - 0 1",
                "4k3/8/n7/4P3/8/8/8/4K3 w - - 0 1",
                "4k3/3p4/4n3/4P3/8/8/8/4K3 w - - 0 1",
                "4k3/8/4N3/4P3/8/8/8/4K3 w - - 0 1",
                "8/8/8/3k4/3P4/3K4/8/8 b - - 0 1",
                "8/3k4/3P4/8/8/8/8/4K3 b - - 0 1",
                "4k3/8/8/8/4p3/4R3/8/4K3 b - - 0 1",
                "r3k3/1P6/1n6/8/8/8/8/R3K3 w - - 0 1",
                "4k3/1p3p2/8/8/8/5B2/1P3P2/4K3 w - - 0 1",
                "2r1k3/2P5/3p4/8/8/3B4/2p5/4K3 w - - 0 1",
                "r1bq1rk1/pp3ppp/2n1pn2/3pP3/3P4/2N2N2/PP3PPP/R1BQ1RK1 w - - 0 1"));
        fens.addAll(lopsided("PN", "pn", 80, 4601));
        fens.addAll(lopsided("PPR", "pb", 80, 4602));
        fens.addAll(lopsided("PQ", "pppr", 80, 4603));
        fens.addAll(placements("pnbr", 80, 4604));
        assertParity(fens, "blocked passed pawns", 200);
    }

    /** Pressure on the enemy king with and without queens, for both colours, in the static evaluator and the feature objective. */
    @Test
    void kingPressureMatchesTheProductionEvaluator() {
        List<String> fens = new ArrayList<>(List.of(
                "6k1/5ppp/8/6NQ/8/8/1B3PPP/6K1 w - - 0 1",
                "6k1/5ppp/5n2/6NQ/8/8/1B3PPP/6K1 w - - 0 1",
                "6k1/1b3ppp/8/8/6nq/8/5PPP/6K1 b - - 0 1",
                "7k/8/8/8/8/8/6Q1/K7 w - - 0 1"));
        fens.addAll(lopsided("QRNBPP", "qrnbpp", 150, 4701));
        fens.addAll(lopsided("RRNBPP", "qnbbpp", 150, 4702));
        assertParity(fens, "king pressure", 250);

        double[] params = EvalParams.extractFromCurrentEval();
        Board attack = new Board(fens.get(0));
        PositionFeatures pf = TunerEvaluator.buildFeatures(TunerPosition.from(attack), 0.5f);
        // 58 middlegame centipawns, counted by hand in KingPressureTest.
        assertEquals(58 * phaseOf(attack) / 24.0, pf.kingPressure, 1e-4);
        assertEquals(TunerEvaluator.evaluateStatic(attack, params), pf.eval(params), 3.0);
    }

    @Test
    void positionsWithMopUpMatchTheProductionEvaluator() {
        List<String> positions = mopUpPositions();
        long active = positions.stream().filter(f -> mopUpActive(new Board(f))).count();
        assertTrue(active >= 200, "only " + active + " of " + positions.size() + " positions have an active mop-up term");
        assertParity(positions, "mop-up positions", 300);
    }

    @Test
    void theMopUpTermIsTheProductionOneAtBothSidesOfThePhaseLimit() {
        // Phase 8 (Q, R, N, B against a lone knight is 9 and one piece fewer is 8) is the last phase at which production
        // can return a non-zero mop-up term. The tuner must agree at 8, where it is active, and at 9, where it never is.
        String phase8 = "7k/8/8/8/8/8/8/KQRNB3 w - - 0 1";
        String phase9 = "7k/8/8/8/8/8/n7/KQRNB3 w - - 0 1";
        Board b8 = new Board(phase8);
        Board b9 = new Board(phase9);
        assertEquals(TunerEvaluator.MOP_UP_PHASE_LIMIT, phaseOf(b8));
        assertEquals(TunerEvaluator.MOP_UP_PHASE_LIMIT + 1, phaseOf(b9));
        int production8 = MopUp.evaluate(b8, phaseOf(b8));
        assertTrue(production8 != 0, "the phase 8 position must have an active mop-up term");
        assertEquals(production8, TunerEvaluator.mopUp(TunerPosition.from(b8), phaseOf(b8)));
        assertEquals(0, MopUp.evaluate(b9, phaseOf(b9)));
        assertEquals(0, TunerEvaluator.mopUp(TunerPosition.from(b9), phaseOf(b9)));
    }

    @Test
    void theFeatureObjectiveCarriesMopUpAsAConstantAndStaysCloseToTheStaticScore() {
        double[] params = EvalParams.extractFromCurrentEval();
        int checked = 0;
        for (String fen : mopUpPositions()) {
            Board board = new Board(fen);
            if (!mopUpActive(board)) continue;
            int phase = phaseOf(board);
            int mopUp = MopUp.evaluate(board, phase);
            PositionFeatures pf = TunerEvaluator.buildFeatures(TunerPosition.from(board), 0.5f);
            assertEquals(mopUp * (24 - phase) / 24.0, pf.fixedOffset, 1e-4, fen);
            // The offset does not depend on any parameter.
            double[] other = params.clone();
            other[EvalParams.IDX_TEMPO] += 10;
            assertEquals(pf.eval(other) - pf.eval(params), 10.0 * (Piece.isWhite(board.getActiveColor()) ? 1 : -1), 1e-3, fen);
            // The objective is a feature sum in floats, the static score truncates per term: loose agreement, as for every
            // other position (TunerReviewRegressionTest). Without the offset the gap here was 49 to 52 cp on average.
            assertEquals(TunerEvaluator.evaluateStatic(board, params), pf.eval(params), 25.0, fen);
            checked++;
        }
        assertTrue(checked >= 200);
    }

    @Test
    void theStaticMseOfTheExportedIntegersIsTheProductionMseOnMopUpPositions() {
        // The MSE a candidate is selected on (the static evaluator on the rounded integers) must be the production
        // evaluator MSE at the production parameters. Before #411 this differed on every mop-up position.
        double[] params = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        List<LabelledPosition> labelled = new ArrayList<>();
        Random rnd = new Random(411);
        for (String fen : mopUpPositions()) {
            labelled.add(new LabelledPosition(TunerPosition.from(new Board(fen)), rnd.nextInt(3) / 2.0));
        }
        double k = 1.1;
        double production = TunerMain.computeProductionEvaluatorMse(labelled, k);
        double staticMse = TunerEvaluator.computeStaticMse(labelled, params, k);
        assertEquals(production, staticMse, 1e-12);
    }

    @Test
    void positionsWithoutMopUpHaveNoOffset() {
        for (String fen : seededPositions(100, 411)) {
            Board board = new Board(fen);
            if (mopUpActive(board)) continue;
            assertEquals(0.0f, TunerEvaluator.buildFeatures(TunerPosition.from(board), 0.5f).fixedOffset, fen);
        }
        // Constructed positions at phase 8 or below with the material difference under the threshold. The tuner does
        // ask the production MopUp for these, so the branch where the term is computed and comes back zero is exercised.
        String[] lowPhase = {
                "4k2r/8/8/8/8/8/P7/R3K3 w - - 0 1",
                "r3k3/p7/8/8/8/8/8/R3K3 b - - 0 1",
                "r3k3/8/8/8/8/8/8/R3K3 w - - 0 1",
                "4k3/8/8/8/8/2B5/1n6/4K3 w - - 0 1",
                "r3k3/1b6/8/8/8/8/P7/R3K3 w - - 0 1",
                "4kn2/8/8/8/8/8/8/R3K3 b - - 0 1",
                "r3k3/pp6/8/8/8/8/PP6/R3K3 w - - 0 1"
        };
        double[] params = EvalParams.extractFromCurrentEval();
        Evaluator evaluator = new Evaluator();
        for (String fen : lowPhase) {
            Board board = new Board(fen);
            assertTrue(phaseOf(board) <= TunerEvaluator.MOP_UP_PHASE_LIMIT, "phase above the limit: " + fen);
            assertEquals(0, MopUp.evaluate(board, phaseOf(board)), "mop-up must be inactive: " + fen);
            assertEquals(0, TunerEvaluator.mopUp(TunerPosition.from(board), phaseOf(board)), fen);
            assertEquals(0.0f, TunerEvaluator.buildFeatures(TunerPosition.from(board), 0.5f).fixedOffset, fen);
            assertEquals(coreWhitePov(evaluator, fen), tunerWhitePov(params, fen), fen);
        }
    }

    @Test
    void kingAndPawnEndingsMatchTheProductionEvaluator() {
        List<String> positions = new ArrayList<>(lopsided("P", "", 400, 530));
        positions.addAll(lopsided("", "p", 400, 531));
        assertParity(positions, "king and pawn against king", 700);

        double[] params = EvalParams.extractFromCurrentEval();
        int drawn = 0;
        for (String fen : positions) {
            TunerPosition position = TunerPosition.from(new Board(fen));
            PositionFeatures features = TunerEvaluator.buildFeatures(position, 0.5f);
            int score = TunerEvaluator.evaluateStatic(position, params);
            assertEquals(score, features.eval(params), 25.0, fen);  // loose for the same reason as above
            if (score == 0) {
                drawn++;
                assertEquals(0, features.indices.length, "a drawn ending has no gradient: " + fen);
                assertEquals(0.0, features.eval(params), 0.0, "a drawn ending is exactly 0: " + fen);
            }
        }
        assertTrue(drawn > 100 && drawn < positions.size() - 100, "drawn: " + drawn);
    }

    @Test
    void handPickedPositionsMatchTheProductionEvaluator() {
        assertParity(List.of(HAND_PICKED), "hand picked", 8);
    }

    @Test
    void atLeastOneThousandDistinctPositionsMatchTheProductionEvaluator() {
        var positions = new ArrayList<>(seededPositions(500, 274));
        String[] kinds = {"", "p", "n", "b", "r", "q", "pr", "pb", "pn", "pnbrq"};
        for (String kind : kinds) {
            positions.addAll(placements(kind, 85, 274));
        }
        assertParity(positions, "seeded games and sparse positions", 1_000);
    }

    @Test
    void oppositeFlankKingsWithAnAttackerMatchTheProductionEvaluator() {
        assertParity(List.of(
                "6kr/5ppp/8/8/8/8/PPP5/1K4R1 w - - 0 1",
                "r4rk1/ppp2ppp/8/8/8/8/PPP2PPP/2KR3R w - - 0 1",
                "2kr3r/ppp2ppp/8/8/8/8/PPP2PPP/R4RK1 b - - 0 1",
                "r1bq1rk1/ppp2ppp/2n5/3p4/3P4/2N5/PPP2PPP/R1BQ1RK1 w - - 0 1"), "opposite flanks", 4);
    }

    @Test
    void connectedPawnsOnTheEdgeFilesDoNotWrapAround() {
        assertParity(List.of(
                "4k3/8/8/8/8/P6P/PP4PP/4K3 w - - 0 1",
                "4k3/pp4pp/p6p/8/8/8/8/4K3 b - - 0 1",
                "4k3/8/8/8/P6p/P6p/8/4K3 w - - 0 1",
                "4k3/8/8/8/7P/P7/8/4K3 w - - 0 1"), "edge file pawns", 4);
    }

    @Test
    void theBaselineParametersComeFromTheProductionEvaluator() {
        double[] p = EvalParams.extractFromCurrentEval();
        var cfg = Evaluator.DEFAULT_CONFIG;
        assertEquals(cfg.bishopPairMg(), p[EvalParams.IDX_BISHOP_PAIR_MG]);
        assertEquals(cfg.rookBehindPasserEg(), p[EvalParams.IDX_ROOK_BEHIND_PASSER_EG]);
        assertEquals(coeusyk.game.chess.core.eval.EvalParams.TEMPO, p[EvalParams.IDX_TEMPO]);
        assertEquals(coeusyk.game.chess.core.eval.EvalParams.HANGING_PENALTY, p[EvalParams.IDX_HANGING_PENALTY]);
        assertEquals(coeusyk.game.chess.core.eval.EvalParams.PASSED_PAWN_RANK_BONUS_EG[6], p[EvalParams.IDX_PASSED_EG_START + 5]);
    }

    /**
     * The tuner keeps its own literal copy of the material baseline. Applying tuned material to the
     * production tables without the tuner literals (or the reverse) is exactly how a tuned candidate ends
     * up optimised on one model and played on another, so the two copies are pinned to each other here.
     */
    @Test
    void theTunerMaterialBaselinesMatchTheProductionTables() {
        double[] p = EvalParams.extractFromCurrentEval();
        int[] types = {Piece.Pawn, Piece.Knight, Piece.Bishop, Piece.Rook, Piece.Queen};
        for (int i = 0; i < types.length; i++) {
            assertEquals(coeusyk.game.chess.core.eval.PieceSquareTables.MG_MATERIAL[types[i]],
                    p[EvalParams.IDX_MATERIAL_START + 2 * i], "MG material, piece type " + types[i]);
            assertEquals(coeusyk.game.chess.core.eval.PieceSquareTables.EG_MATERIAL[types[i]],
                    p[EvalParams.IDX_MATERIAL_START + 2 * i + 1], "EG material, piece type " + types[i]);
        }
    }
}
