package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.BooleanSupplier;
import java.util.function.Predicate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A node must not claim a forced mate that legal moves refute (issue #495).
 *
 * <p>Futility pruning and losing-capture pruning skip moves at depth 1 and 2. When every move that was searched loses to
 * mate, the node reports a mated score although the skipped moves were never looked at. The nodes used here were recorded
 * inside real searches of both evaluators ({@code regression/unproven-mated-scores.tsv}) and are searched again through the
 * real {@code alphaBeta} at the recorded depth, ply and window.
 *
 * <p>Whether a mate exists is decided by {@link #mated} and {@link #mates}, which try every legal move and use no
 * evaluation and no search code.
 *
 * <p>A node that is about to claim a mated score searches its skipped moves first. {@link Feature#MATE_VERIFY} switches that
 * off and brings the defect back. The first nine tests were written before the correction and failed without it.
 */
class UnprovenMateScoreTest {

    private static final int MATE = Searcher.MATE_SCORE;
    private static final int MATE_RANGE = Searcher.MATE_SCORE - Searcher.MAX_PLY;
    private static final int WIDE = 1_000_000;

    /** Used only where a node hands back its alpha. An alpha can be a mate 46 plies away, which no solver can decide. */
    private static final int LONGEST_PROOF = 8;

    /** One recorded node. {@code pliesToMate} is the distance its recorded score claims. */
    private record Node(String evaluator, String rule, boolean proven, int score, int pliesToMate, int depth, int ply,
                        int alpha, int beta, int iteration, String fen, String defences) {
        boolean alphaIsMated() {
            return alpha <= -MATE_RANGE;
        }
    }

    // ---- The defect ----

    @Test
    void futilityPruningMustNotHideTheQuietMovesThatAvoidTheMate() {
        Node node = recorded("CLASSICAL", "6k1/1b3p1p/1p4p1/1P6/P7/2b5/4rPPP/2R3K1 w - - 0 22");
        assertEquals("FUTILITY", node.rule());
        assertClaimIsProven(node, search(node, SearchSwitches.production()));
    }

    @Test
    void losingCapturePruningMustNotHideTheOnlyDefenceInAnOrdinaryWindow() {
        Node node = recorded("EMPYREAN_1", "7k/5Qb1/7p/3pP2P/p1p2P2/2q1B3/6RK/8 b - - 0 60");
        assertEquals("c3e5", node.defences());
        assertFalse(node.alphaIsMated());
        assertClaimIsProven(node, search(node, SearchSwitches.production()));
    }

    /** Alpha is a mated score here, so a correction that only returns alpha still hands up a mate that does not exist. */
    @Test
    void losingCapturePruningMustNotHideTheOnlyDefenceInAMatedWindow() {
        Node node = recorded("CLASSICAL", "1rb2r1k/pp1Nb1p1/2pp2Q1/6Np/3P3P/4P1P1/PP3P2/R1B1K2R b KQ - 0 14");
        assertEquals("LOSING_CAPTURE", node.rule());
        assertEquals("e7g5", node.defences());
        assertTrue(node.alphaIsMated());
        assertClaimIsProven(node, search(node, SearchSwitches.production()));
    }

    /**
     * Black is mated two plies later, at ply 14. Alpha is a mate at ply 9, before the node, and comes back as its score.
     * The first search has the mate distance bounds off: the window lies below every score at ply 12, so the node bound
     * would answer the node without searching a move and the verification would not be reached. The second search is as
     * configured, with the same position and window at ply 9, where the window is open. Ply 9 is a constructed window and
     * not a recorded one. It keeps a node whose moves are all skipped verified while the bounds are on.
     */
    @Test
    void aNodeWithEveryMoveSkippedMustNotReturnAMatedAlpha() {
        Node node = recorded("CLASSICAL", "rBk5/P3P3/1PK5/8/8/8/8/8 b - - 2 56");
        assertEquals("EVERY_MOVE", node.rule());
        assertEquals(2, MovesGenerator.generate(board(node.fen()), new int[256]));
        assertClaimIsProven(node, search(node, SearchSwitches.withOff(Feature.MATE_DISTANCE)));

        Node open = atPlyNine(node);
        assertFalse(closedByMateDistance(open));
        assertClaimIsProven(open, search(open, SearchSwitches.production()));
    }

    @Test
    void noRecordedNodeClaimsAMateThatLegalMovesRefute() {
        List<String> wrong = new ArrayList<>();
        List<Node> nodes = nodes(n -> !n.proven());
        for (Node node : nodes) {
            int score = search(node, SearchSwitches.production());
            if (!claimIsProven(node, score)) {
                wrong.add(node.evaluator() + " " + node.rule() + " " + score + " " + node.fen());
            }
        }
        assertTrue(wrong.isEmpty(), () -> wrong.size() + " of " + nodes.size() + " nodes claim a mate that legal moves refute:\n"
                + String.join("\n", wrong));
    }

    /**
     * The whole search from the root, unmodified, as {@code go depth 6} runs it. The position is from a match game. Qxe5+
     * is right and does mate, in nine plies. The search announces seven, because a skipped move hides the longer defence,
     * and iterative deepening stops at a mate score, so the answer stands.
     */
    @Test
    void theRootMustNotAnnounceAMateThatLegalMovesRefute() {
        String fen = "1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34";
        int score = new Searcher().searchDepth(board(fen), 6).scoreCp();
        int plies = MATE - Math.abs(score);
        assertTrue(score < MATE_RANGE || mates(board(fen), plies),
                () -> "the root announces mate in " + plies + " plies, legal moves refute it");
        assertTrue(score > -MATE_RANGE || mated(board(fen), plies),
                () -> "the root announces being mated in " + plies + " plies, legal moves refute it");
    }

    /** The whole search from the root, unmodified. The claim is read from the table entry the search left behind. */
    @Test
    void aRootMoveMustNotBeRefutedByAMateThatDoesNotExist() {
        TranspositionTable table = new TranspositionTable(16);
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(table);
        Board board = board("1k1rb3/4r3/pp3b2/n1p3Rp/5N1P/2P5/PP3N2/RKB5 w - - 3 25");
        searcher.searchDepth(board, 4);

        board.makeMove(new Move(square("g5"), square("d5")));
        assertTableHoldsNoFalseMate(table, board);
    }

    /**
     * The whole search from the root again. Black mates in seven plies here and the table says five. Singular extension
     * reads stored scores without the mate guard that table cutoffs have. One iteration later it read these entries and
     * extended Kg3 because of them.
     */
    @Test
    void singularExtensionMustNotFindAStoredMateThatDoesNotExist() {
        TranspositionTable table = new TranspositionTable(64);
        Searcher searcher = new Searcher();
        searcher.setSharedTranspositionTable(table);
        searcher.searchDepth(board("8/B1b5/8/8/PP6/5knp/7K/8 b - - 7 64"), 10);

        assertTableHoldsNoFalseMate(table, board("8/B1b5/8/P7/1P2n3/5k2/7p/7K b - - 0 66"));
        assertTableHoldsNoFalseMate(table, board("8/B1b5/8/1P6/P3n3/5k2/7p/7K b - - 0 66"));
        assertTableHoldsNoFalseMate(table, board("8/2b5/8/2B5/PP2n3/5k2/7p/7K b - - 1 66"));
    }

    /**
     * The static value of this node is -668 and alpha is -305. Any ordinary result near alpha is above the static value and
     * moves the correction up, so only a mated score takes it to the lower cap.
     */
    @Test
    void anUnprovenMateMustNotDriveTheCorrectionHistoryToItsCap() throws Exception {
        Node node = recorded("CLASSICAL", "6k1/1b3p1p/1p4p1/1P6/P7/2b5/4rPPP/2R3K1 w - - 0 22");
        Searcher searcher = searcher(node, SearchSwitches.production());
        alphaBeta(searcher, board(node.fen()), node);

        Field field = Searcher.class.getDeclaredField("correctionHistory");
        field.setAccessible(true);
        int lowest = 0;
        for (int entry : ((int[][]) field.get(searcher))[0]) {
            lowest = Math.min(lowest, entry);
        }
        // The node is the only one below this call where White updates the table: its grandchildren are quiescence nodes.
        int cap = -256 * 32;
        assertTrue(lowest > cap, "one unproven mate moved the correction to its cap of " + cap);
    }

    // ---- What must stay true. These passed before the correction as well. ----

    @Test
    void legalMovesDecideTheRecordedVerdicts() {
        List<Node> nodes = nodes(n -> true);
        assertEquals(nodes.size(), nodes(Node::proven).size() + nodes(n -> !n.proven()).size());
        assertTrue(nodes(n -> !n.proven()).size() >= 190, "the recorded false claims must not go missing");
        assertTrue(nodes(Node::proven).size() >= 65, "the recorded true claims must not go missing");
        for (Node node : nodes) {
            assertEquals(node.pliesToMate(), MATE + node.score() - node.ply(), node.fen());
            assertEquals(node.proven(), mated(board(node.fen()), node.pliesToMate()), node.fen());
        }
    }

    @Test
    void theSolverKnowsMateStalemateAndDistance() {
        assertTrue(mated(board("R5k1/5ppp/8/8/8/8/8/6K1 b - - 0 1"), 0));
        assertFalse(mated(board("k7/2Q5/1K6/8/8/8/8/8 b - - 0 1"), LONGEST_PROOF), "stalemate is not mate");
        Board mateInTwo = board("7k/8/8/8/8/8/R7/1R4K1 w - - 0 1");
        assertFalse(mates(mateInTwo, 1));
        assertTrue(mates(mateInTwo, 3));
    }

    /** With the two rules off the same nodes make no false claim, so the skipped moves are the cause. */
    @Test
    void withoutTheTwoRulesNoRecordedNodeMakesAFalseClaim() {
        SearchSwitches off = SearchSwitches.withOff(Feature.FUTILITY, Feature.SEE_PRUNE);
        SearchSwitches offAtClosed = SearchSwitches.withOff(Feature.FUTILITY, Feature.SEE_PRUNE, Feature.MATE_DISTANCE);
        closedNode();
        for (Node node : nodes(n -> !n.proven())) {
            assertClaimIsProven(node, search(node, closedByMateDistance(node) ? offAtClosed : off));
        }
    }

    /**
     * Here alpha is a mated score and the mate is real. A correction must search the skipped capture and still find it. The
     * search is fail-soft, so the node returns the mate it found also when that is below alpha.
     *
     * <p>Where the recorded score is the shortest mate it must come back exactly. In eight nodes it is a longer one, a bound
     * that depends on which mating reply is tried first. There the node must still find a mate below its alpha, and that
     * mate must be real.
     */
    @Test
    void trueMatesInAMatedWindowKeepTheirScore() {
        List<Node> nodes = nodes(n -> n.proven() && n.alphaIsMated());
        assertTrue(nodes.stream().filter(n -> n.evaluator().equals("CLASSICAL")).count() >= 17);
        int exact = 0;
        for (Node node : nodes) {
            int score = search(node, SearchSwitches.production());
            if (!mated(board(node.fen()), node.pliesToMate() - 2)) {
                exact++;
                assertEquals(node.score(), score, node.fen());
            } else {
                assertTrue(node.score() < node.alpha() ? score < node.alpha() : score <= node.alpha(),
                        () -> score + " does not claim the mate, alpha " + node.alpha() + " " + node.fen());
                // A mate within fewer plies is one within more, so the solver is not asked beyond the recorded distance.
                assertTrue(mated(board(node.fen()), Math.min(MATE + score - node.ply(), node.pliesToMate())),
                        () -> score + " claims a mate that legal moves refute: " + node.fen());
            }
        }
        assertEquals(50, nodes.size(), "true nodes with a mated alpha");
        assertEquals(42, exact, "nodes whose recorded score is the shortest mate");
    }

    /** In an ordinary window the node may return the mate or any other fail low, but it must not fail high. */
    @Test
    void trueMatesInAnOrdinaryWindowStillFailLow() {
        for (Node node : nodes(n -> n.proven() && !n.alphaIsMated())) {
            int score = search(node, SearchSwitches.production());
            assertTrue(score <= node.alpha(), () -> score + " " + node.fen());
        }
    }

    @Test
    void aProvenMateIsReportedInEveryKindOfWindow() {
        // White mates in three plies, and after the first move Black is mated in two.
        String mating = "7k/8/8/8/8/8/R7/1R4K1 w - - 0 1";
        String mated = "7k/R7/8/8/8/8/8/1R4K1 b - - 1 1";
        assertTrue(mates(board(mating), 3) && !mates(board(mating), 1));
        assertTrue(mated(board(mated), 2) && !mated(board(mated), 0));

        for (String evaluator : List.of("CLASSICAL", "EMPYREAN_1")) {
            int win = MATE - 1 - 3;
            assertEquals(win, search(evaluator, mating, 3, -WIDE, WIDE), "open window");
            assertTrue(search(evaluator, mating, 3, 0, 1) >= 1, "ordinary window, fails high");
            assertEquals(win, search(evaluator, mating, 3, win - 1, win), "window at the mating score, fails high");
            assertTrue(search(evaluator, mating, 3, win, win + 1) <= win, "window above the mating score, fails low");

            int loss = -(MATE - 1 - 2);
            assertEquals(loss, search(evaluator, mated, 2, -WIDE, WIDE), "open window");
            assertTrue(search(evaluator, mated, 2, 0, 1) <= 0, "ordinary window, fails low");
            assertEquals(loss, search(evaluator, mated, 2, loss, loss + 1), "window at the mated score, fails low");
            assertTrue(search(evaluator, mated, 2, loss - 1, loss) >= loss, "window below the mated score, fails high");
        }
    }

    @Test
    void theRootStillReportsAProvenMate() {
        Board board = board("7k/8/8/8/8/8/R7/1R4K1 w - - 0 1");
        assertEquals(MATE - 3, new Searcher().searchDepth(board, 4).scoreCp());
    }

    // ---- Late quiet pruning on the static value (skips quiet moves from depth 3) ----

    /**
     * The side to move is far behind, so the rule acts all through the tree, and every move but one quiet move is mated
     * at once. The search still has to play that move.
     */
    @Test
    void theOnlyDefenceIsStillPlayedWithLateQuietsSkipped() {
        for (String[] f : new String[][] {
                {"4r1k1/5ppp/8/5NQ1/4B3/8/5PPP/4R1K1 b - - 0 1", "g7g6"},
                {"4r1k1/4Pppp/6P1/5N2/8/2Q5/5PPP/4R1K1 b - - 0 1", "f7f6"},
                {"6k1/5pp1/6p1/p5N1/P2Q4/7P/1rn2PB1/2R3K1 b - - 0 32", "b2b8"}}) {
            assertEquals(1, movesThatAvoidMateAtOnce(board(f[0])), f[1] + " is the only defence: " + f[0]);
            Searcher searcher = new Searcher(true, true, true, true, true, true, SearchSwitches.production());
            SearchResult result = searcher.searchDepth(board(f[0]), 7);

            assertEquals(f[1], uci(result.bestMove()), f[0]);
            assertTrue(result.scoreCp() > -MATE_RANGE, () -> result.scoreCp() + " " + f[0]);
            assertTrue(searcher.lateQuietStaticSkipsForTesting() > 0, "the rule acts in this search: " + f[0]);
        }
    }

    /**
     * The guard on the best score, through the real {@code alphaBeta}. Black's four pawn moves are tried first and each
     * allows a mate in one. The six rook moves come after them, are quiet and reducible, and only Rg8-b8 stops the mate.
     * The window is a null window at the static value, so the rule would skip every rook move. White has only pawns, so
     * reverse futility and null move pruning cannot end a reply before it finds the mate. Without the guard the node
     * claims to be mated.
     */
    @Test
    void lateQuietsAreSearchedWhileEveryMoveBeforeThemWasMated() {
        String fen = "k5r1/2P3pp/KP6/8/8/8/8/8 b - - 0 1";
        int[] moves = new int[256];
        assertEquals(10, MovesGenerator.generate(board(fen), moves));
        // No capture, no killer and no history at this node, so the moves are tried in the order they are generated.
        for (int i = 0; i < 4; i++) {
            assertEquals(Piece.Pawn, Piece.type(board(fen).getPiece(Move.from(moves[i]))));
        }
        assertEquals(1, movesThatAvoidMateAtOnce(board(fen)));
        for (String evaluator : List.of("CLASSICAL", "EMPYREAN_1")) {
            EvaluatorStrategy atNode = evaluator(evaluator);
            atNode.reset(board(fen));
            int alpha = atNode.evaluate(board(fen));
            int score = search(evaluator, fen, 3, alpha, alpha + 1);
            assertTrue(score > -MATE_RANGE, () -> evaluator + " returns " + score + ", Rg8-b8 avoids the mate");
        }
    }

    /** The recorded windows of #495, searched at the depths this rule acts at, with the two rules of #495 off. */
    @Test
    void noMatedScoreComesFromSkippedLateQuiets() {
        SearchSwitches off = SearchSwitches.withOff(Feature.FUTILITY, Feature.SEE_PRUNE);
        SearchSwitches offAtClosed = SearchSwitches.withOff(Feature.FUTILITY, Feature.SEE_PRUNE, Feature.MATE_DISTANCE);
        closedNode();
        long skips = 0;
        for (Node node : nodes(n -> !n.proven())) {
            for (int depth = 3; depth <= 6; depth++) {
                Node deeper = new Node(node.evaluator(), node.rule(), false, node.score(), node.pliesToMate(), depth,
                        node.ply(), node.alpha(), node.beta(), Math.max(node.iteration(), depth + 1), node.fen(),
                        node.defences());
                Searcher searcher = searcher(deeper, closedByMateDistance(deeper) ? offAtClosed : off);
                assertClaimIsProven(deeper, alphaBeta(searcher, board(node.fen()), deeper));
                skips += searcher.lateQuietStaticSkipsForTesting();
            }
        }
        assertTrue(skips > 0, "the rule must act in these searches, or they show nothing about it");
    }

    private static int movesThatAvoidMateAtOnce(Board board) {
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        int avoiding = 0;
        for (int i = 0; i < count; i++) {
            board.makeMove(moves[i]);
            if (!mates(board, 1)) {
                avoiding++;
            }
            board.unmakeMove();
        }
        return avoiding;
    }

    // ---- How the correction works ----

    /** The switch is the only difference, so the recorded false claims are still in the fixtures and not gone by accident. */
    @Test
    void withTheVerificationOffEveryRecordedFalseClaimComesBack() {
        for (Node node : openNodes(n -> !n.proven())) {
            assertEquals(node.score(), search(node, SearchSwitches.withOff(Feature.MATE_VERIFY)), node.fen());
        }
        Node closed = closedNode();
        SearchSwitches off = SearchSwitches.withOff(Feature.MATE_VERIFY, Feature.MATE_DISTANCE);
        assertEquals(closed.score(), search(closed, off), closed.fen());
    }

    @Test
    void onlyAMatedClaimWithSkippedMovesIsVerified() {
        Searcher searcher = new Searcher();
        assertTrue(searcher.mustSearchSkippedMoves(1, -MATE + 9, -305));
        assertTrue(searcher.mustSearchSkippedMoves(1, -MATE_RANGE, -305), "the longest mate");
        assertFalse(searcher.mustSearchSkippedMoves(1, -MATE_RANGE + 1, -305), "not a mate");
        assertFalse(searcher.mustSearchSkippedMoves(0, -MATE + 9, -305), "no move was skipped");
        assertFalse(searcher.mustSearchSkippedMoves(1, MATE - 9, -305), "the side to move mates");
        // -WIDE is the best score of a node that searched no move. Such a node returns alpha.
        assertTrue(searcher.mustSearchSkippedMoves(2, -WIDE, -MATE + 9), "every move skipped, alpha is a mate");
        assertFalse(searcher.mustSearchSkippedMoves(2, -WIDE, -305), "every move skipped, alpha is ordinary");
    }

    /**
     * The evaluator sees every move that is made, so it knows which moves the node really searched. A move searched twice
     * would also be rewarded or penalized twice in the quiet history. Razoring is off here, because it runs a quiescence
     * search at the node itself, and the captures of that search would be logged as moves of the node.
     */
    @Test
    void aMatedClaimRestsOnEveryLegalMoveAndNoMoveIsSearchedTwice() {
        int claims = 0;
        int withdrawn = 0;
        List<Node> classical = openNodes(n -> n.evaluator().equals("CLASSICAL"));
        classical.add(closedNode());
        for (Node node : classical) {
            SearchSwitches switches = closedByMateDistance(node)
                    ? SearchSwitches.withOff(Feature.RAZORING, Feature.MATE_DISTANCE)
                    : SearchSwitches.withOff(Feature.RAZORING);
            Searcher searcher = searcher(node, switches);
            MoveLog log = new MoveLog();
            searcher.setEvaluatorStrategy(log);
            int score = alphaBeta(searcher, board(node.fen()), node);

            assertTrue(searcher.mateVerificationsForTesting() > 0, node.fen());
            assertEquals(log.moves.size(), log.moves.stream().distinct().count(), "a move was searched twice: " + node.fen());
            assertEquals(0, log.height, "every move was taken back");
            if (score <= -MATE_RANGE && score < node.beta()) {
                claims++;
                assertEquals(MovesGenerator.generate(board(node.fen()), new int[256]), log.moves.size(), node.fen());
            } else {
                withdrawn++;
            }
        }
        assertTrue(claims >= 15 && withdrawn >= 50, claims + " claims, " + withdrawn + " withdrawn");
    }

    /**
     * The search is stopped at every node in turn, so also inside the verification. The unproven score must not be stored.
     * The sample is every eighth recorded false claim, starting at the first, and the count of 50 belongs to it. It runs
     * with the mate distance bounds off, which leaves the tree the sample and the count were set on. The tests below stop
     * every recorded node, as configured and with the bounds off, and one constructed node as configured.
     */
    @Test
    void anInterruptedVerificationStoresNothingAndRestoresTheState() {
        List<Node> nodes = nodes(n -> !n.proven());
        int interrupted = 0;
        for (int i = 0; i < nodes.size(); i += 8) {
            Node node = nodes.get(i);
            for (int stopAt = 1; ; stopAt++) {
                TranspositionTable table = new TranspositionTable(1);
                Searcher searcher = searcher(node, SearchSwitches.withOff(Feature.MATE_DISTANCE));
                searcher.setSharedTranspositionTable(table);
                EvaluatorStrategy evaluator = evaluator(node);
                searcher.setEvaluatorStrategy(evaluator);
                Board board = board(node.fen());
                long key = board.getZobristHash();
                evaluator.reset(board);
                int before = evaluator.evaluate(board);

                int[] entriesLeft = {stopAt};
                alphaBeta(searcher, board, node, () -> --entriesLeft[0] < 0);

                assertEquals(node.fen(), board.toFen());
                assertEquals(key, board.getZobristHash());
                assertEquals(before, evaluator.evaluate(board), node.fen());
                if (entriesLeft[0] >= 0) {
                    break; // the search ended before the stop
                }
                if (searcher.mateVerificationsForTesting() > 0) {
                    interrupted++;
                }
                assertEquals(TranspositionTable.MISS, table.probeData(key), node.fen() + " stopped at entry " + stopAt);
                assertEquals(0, lowestCorrection(searcher, board), node.fen() + " stopped at entry " + stopAt);
            }
        }
        assertTrue(interrupted >= 50, "only " + interrupted + " searches were stopped inside a verification");
    }

    /**
     * Every recorded false claim as configured, stopped at each of its node entries in turn. {@link #stopsOn} says what
     * holds at every stop, and that every node which searches its own skipped moves is stopped while it does. The floors
     * here say that the stops reach that pass, as the count of 50 above does for its sample. Not every node has it: the
     * mate distance closes one, and under another a node further down takes the claim back first.
     */
    @Test
    void aStopAtAnyEntryOfAnyRecordedNodeLeavesNothingBehind() {
        Reached reached = stopsOn(nodes(n -> !n.proven()), SearchSwitches.production(), false);

        assertReachedTheRecordedVerifications(reached);
    }

    /** The same with the mate distance bounds off, at every entry inside a verification. */
    @Test
    void aStopInsideAnyVerificationLeavesNothingBehindWithTheMateDistanceBoundsOff() {
        Reached reached = stopsOn(nodes(n -> !n.proven()), SearchSwitches.withOff(Feature.MATE_DISTANCE), true);

        assertReachedTheRecordedVerifications(reached);
        assertTrue(reached.nodesStartingWithNoMoveSearched > 0, "no node starts its verification with no move searched");
    }

    /**
     * A verification that starts with no move searched, stopped as configured. The one recorded node of that case is closed
     * by the node bound, so the case uses the same position and window at ply 9, where the window is open. That is a
     * constructed window and not a recorded one.
     */
    @Test
    void aStopInAVerificationThatStartsWithNoMoveSearchedLeavesNothingBehind() {
        Node open = atPlyNine(recorded("CLASSICAL", "rBk5/P3P3/1PK5/8/8/8/8/8 b - - 2 56"));
        assertEquals("EVERY_MOVE", open.rule());
        assertFalse(closedByMateDistance(open));

        Reached reached = stopsOn(List.of(open), SearchSwitches.production(), false);

        assertEquals(1, reached.nodesStartingWithNoMoveSearched, "the node searched a move before its verification");
        assertTrue(reached.insideItsOwn > 0, "no stop inside the node's own verification");
    }

    private static void assertReachedTheRecordedVerifications(Reached reached) {
        assertTrue(reached.nodesStoppedInsideTheirOwn >= 150,
                "only " + reached.nodesStoppedInsideTheirOwn + " nodes were stopped inside their own verification");
        assertTrue(reached.insideItsOwn >= 500,
                "only " + reached.insideItsOwn + " stops fell inside the recorded node's own verification");
    }

    /** Budgets that end the search before, inside and after the verifications of the position with the false announcement. */
    @Test
    void noNodeBudgetMakesTheRootAnnounceAMateThatDoesNotExist() {
        String fen = "1r2k3/5pQp/8/p3q3/4Pp2/6NP/b5P1/3R3K w - - 0 34";
        assertFalse(mates(board(fen), 7));
        for (EvaluatorStrategy evaluator : List.of(new ClassicalEvaluator(), new NnueEvaluator(Network.EMPYREAN_1))) {
            for (long budget = 500; budget <= 60_000; budget += 700) {
                Searcher searcher = new Searcher();
                searcher.setEvaluatorStrategy(evaluator);
                int score = searcher.searchNodes(board(fen), budget).scoreCp();
                assertTrue(score < MATE_RANGE || MATE - score >= 9, "budget " + budget + " announces " + score);
            }
        }
    }

    /**
     * One halfmove before the fifty-move rule a quiet piece move draws. The first skipped move is one here, so it takes the
     * claim back, cuts off and is rewarded in the quiet history, once.
     */
    @Test
    void aSkippedMoveThatDrawsByTheFiftyMoveRuleTakesTheClaimBackAndIsRewardedOnce() {
        Node node = recorded("CLASSICAL", "8/3r3k/1b4p1/7p/7P/6p1/3p2P1/1R5K w - - 0 48");
        String lastHalfmove = "8/3r3k/1b4p1/7p/7P/6p1/3p2P1/1R5K w - - 99 97";
        SearchSwitches off = SearchSwitches.withOff(Feature.MATE_VERIFY);
        assertTrue(alphaBeta(searcher(node, off), board(lastHalfmove), node) <= -MATE_RANGE, "the false claim without it");

        Searcher searcher = searcher(node, SearchSwitches.production());
        QuietHistory history = new QuietHistory();
        searcher.setQuietHistory(history);
        assertEquals(0, alphaBeta(searcher, board(lastHalfmove), node), "a draw, which is better than alpha");
        List<Integer> rewards = new ArrayList<>();
        for (int[] row : history.table()) {
            for (int value : row) {
                if (value >= QuietHistory.bonus(node.depth())) {
                    rewards.add(value);
                }
            }
        }
        assertEquals(List.of(QuietHistory.bonus(node.depth())), rewards);
    }

    /** The lowest correction entry of the side to move, zero when this side has learned nothing. */
    private static int lowestCorrection(Searcher searcher, Board board) {
        try {
            Field field = Searcher.class.getDeclaredField("correctionHistory");
            field.setAccessible(true);
            int side = board.toFen().split(" ")[1].equals("w") ? 0 : 1;
            return java.util.Arrays.stream(((int[][]) field.get(searcher))[side]).min().orElseThrow();
        } catch (ReflectiveOperationException e) {
            throw new AssertionError(e);
        }
    }

    // ---- Stopping a search, with the searcher watched ----

    /** What the stops of {@link #stopsOn} reached. */
    private static final class Reached {
        /** Stops that fell inside the verification of the node the search started at. */
        int insideItsOwn;
        int nodesStoppedInsideTheirOwn;
        /** Nodes whose uninterrupted search turns to the skipped moves before it has made any move. */
        int nodesStartingWithNoMoveSearched;
    }

    /**
     * Stops the search of each node at its node entries, one stop to a search: at each entry in turn, or only at those
     * inside a verification. At every stop:
     * <ul>
     * <li>no further node is entered and no further move is made;</li>
     * <li>from the entry that sees the stop until the call returns nothing is stored in the table, and the correction
     * history, the quiet history and the killers do not change;</li>
     * <li>the recorded node has no table entry;</li>
     * <li>the board and its key are as before, every move was taken back in the evaluator, and it gives the same value.</li>
     * </ul>
     * One uninterrupted search of the node comes first and lists the entries. It checks that no node stores or learns
     * anything between two of its own moves, and the change to the skipped moves lies between two moves. A stopped search
     * runs as this one does up to the stop, so a node that is stopped while it searches has stored and learned nothing.
     *
     * <p>A node that makes a move among its skipped moves in that search must be stopped there at least once, and no other
     * node can be.
     */
    private static Reached stopsOn(List<Node> nodes, SearchSwitches switches, boolean onlyInsideAVerification) {
        Reached reached = new Reached();
        for (Node node : nodes) {
            int[] plainEntries = {0};
            int score = alphaBeta(searcher(node, switches), board(node.fen()), node, () -> {
                plainEntries[0]++;
                return false;
            });
            Watch whole = new Watch(node, switches);
            whole.checkBetweenMoves = true;
            List<Integer> stopAfter = new ArrayList<>();
            int[] entries = {0};
            assertEquals(score, alphaBeta(whole.searcher, board(node.fen()), node, () -> {
                whole.entered();
                if (!onlyInsideAVerification || whole.insideItsOwn() || whole.insideOneBelow()) {
                    stopAfter.add(entries[0]);
                }
                entries[0]++;
                return false;
            }), "the watched search is another search: " + node.fen());
            assertEquals(plainEntries[0], entries[0], "the watched search is another search: " + node.fen());

            int insideItsOwn = 0;
            for (int passed : stopAfter) {
                Watch watch = new Watch(node, switches);
                Board board = board(node.fen());
                long key = board.getZobristHash();
                int value = watch.evaluator.evaluate(board);
                Stop stop = new Stop(watch, passed);
                alphaBeta(watch.searcher, board, node, stop);
                String where = node.fen() + " stopped after " + passed + " entries";

                assertTrue(stop.atStop != null, "the search ended before the stop: " + where);
                assertEquals(node.fen(), board.toFen(), "the board is not restored: " + where);
                assertEquals(key, board.getZobristHash(), "the key is not restored: " + where);
                assertEquals(0, watch.height, "a move was not taken back in the evaluator: " + where);
                assertEquals(value, watch.evaluator.evaluate(board), "the evaluator gives another value: " + where);
                assertEquals(0, stop.entriesAfter, "a node was entered after the stop: " + where);
                assertEquals(stop.movesMade, watch.movesMade, "a move was made after the stop: " + where);
                watch.assertNothingLearnedSince(stop.atStop, "after the stop: " + where);
                assertEquals(TranspositionTable.MISS, watch.table.probeData(key), "the node has a table entry: " + where);

                if (stop.insideItsOwn) {
                    insideItsOwn++;
                }
            }
            assertEquals(whole.searchedItsSkippedMoves(), insideItsOwn > 0,
                    "stops inside the node's own verification against its uninterrupted search: " + node.fen());
            reached.insideItsOwn += insideItsOwn;
            if (insideItsOwn > 0) {
                reached.nodesStoppedInsideTheirOwn++;
            }
            if (whole.startedWithNoMoveSearched) {
                reached.nodesStartingWithNoMoveSearched++;
            }
        }
        return reached;
    }

    /** What a search leaves for the nodes after it. */
    private record Learned(long tableStores, int[][] correction, int[][] quiet, int[][] killers) {
    }

    /**
     * Stands where the searcher keeps its evaluator and passes every call on, so it sees each move that is made and taken
     * back. It takes the field directly: {@code setEvaluatorStrategy} would switch razoring on for the network.
     *
     * <p>A node raises the verification count between two of its own moves when it turns to its skipped moves. A count that
     * differs, at a move, from the one seen when the search last came back to that height therefore says that the node
     * making the move is in its verification.
     */
    private static final class Watch implements EvaluatorStrategy {
        final Searcher searcher;
        final EvaluatorStrategy evaluator;
        final TranspositionTable table = new TranspositionTable(1, true);
        private final QuietHistory history = new QuietHistory();
        private final long[] verificationsSeen = new long[2 * Searcher.MAX_PLY];
        private final boolean[] verifying = new boolean[2 * Searcher.MAX_PLY];
        private final Learned[] atReturn = new Learned[2 * Searcher.MAX_PLY];
        boolean checkBetweenMoves;
        boolean startedWithNoMoveSearched;
        int height;
        int movesMade;
        private int movesFromTheNode;
        private long tableStores;

        Watch(Node node, SearchSwitches switches) {
            searcher = searcher(node, switches);
            searcher.setSharedTranspositionTable(table);
            searcher.setQuietHistory(history);
            evaluator = (EvaluatorStrategy) read(searcher, "evaluator");
            try {
                Field field = Searcher.class.getDeclaredField("evaluator");
                field.setAccessible(true);
                field.set(searcher, this);
            } catch (ReflectiveOperationException e) {
                throw new AssertionError(e);
            }
            countStores();
        }

        private void countStores() {
            table.beginHelperDiagnostics(0, 0, table.diagnosticSnapshot(), () -> false);
        }

        Learned learned() {
            tableStores += table.endHelperDiagnostics().writes();
            countStores();
            return new Learned(tableStores, copy((int[][]) read(searcher, "correctionHistory")), copy(history.table()),
                    copy((int[][]) read(searcher, "killerMoves")));
        }

        void assertNothingLearnedSince(Learned then, String where) {
            Learned now = learned();
            assertEquals(then.tableStores(), now.tableStores(), "table stores " + where);
            assertTrue(Arrays.deepEquals(then.correction(), now.correction()), "correction history " + where);
            assertTrue(Arrays.deepEquals(then.quiet(), now.quiet()), "quiet history " + where);
            assertTrue(Arrays.deepEquals(then.killers(), now.killers()), "killer moves " + where);
        }

        /** True once the node the search started at has made a move among its skipped moves. */
        boolean searchedItsSkippedMoves() {
            return verifying[0];
        }

        /** True while the recorded node itself searches its skipped moves. */
        boolean insideItsOwn() {
            return height > 0 && verifying[0];
        }

        /** True while a node further down, still on the way to the node entered now, searches its skipped moves. */
        boolean insideOneBelow() {
            for (int h = 1; h < height; h++) {
                if (verifying[h]) {
                    return true;
                }
            }
            return false;
        }

        /** Called as each node is entered, which is where the search asks whether to stop. */
        void entered() {
            verifying[height] = false;
            cameBack();
        }

        private void cameBack() {
            verificationsSeen[height] = searcher.mateVerificationsForTesting();
            if (checkBetweenMoves) {
                atReturn[height] = learned();
            }
        }

        private void makes() {
            if (checkBetweenMoves) {
                assertNothingLearnedSince(atReturn[height], "between two moves of a node " + height + " moves down");
            }
            if (searcher.mateVerificationsForTesting() != verificationsSeen[height]) {
                startedWithNoMoveSearched |= height == 0 && movesFromTheNode == 0;
                verifying[height] = true;
            }
            if (height == 0) {
                movesFromTheNode++;
            }
            height++;
            movesMade++;
        }

        private void takesBack() {
            height--;
            cameBack();
        }

        @Override
        public int evaluate(Board board) {
            return evaluator.evaluate(board);
        }

        @Override
        public void reset(Board board) {
            evaluator.reset(board);
        }

        @Override
        public void onMake(Board board, int move, int capturedPiece) {
            makes();
            evaluator.onMake(board, move, capturedPiece);
        }

        @Override
        public void onUnmake() {
            takesBack();
            evaluator.onUnmake();
        }

        @Override
        public void onMakeNull() {
            makes();
            evaluator.onMakeNull();
        }

        @Override
        public void onUnmakeNull() {
            takesBack();
            evaluator.onUnmakeNull();
        }
    }

    /** Lets {@code passed} node entries pass and stops the search from the next one on. */
    private static final class Stop implements BooleanSupplier {
        private final Watch watch;
        private int entriesLeft;
        /** Null while the search has not been stopped. */
        Learned atStop;
        int movesMade;
        int entriesAfter;
        boolean insideItsOwn;

        Stop(Watch watch, int passed) {
            this.watch = watch;
            this.entriesLeft = passed;
        }

        @Override
        public boolean getAsBoolean() {
            if (atStop != null) {
                entriesAfter++;
                return true;
            }
            watch.entered();
            if (--entriesLeft >= 0) {
                return false;
            }
            atStop = watch.learned();
            movesMade = watch.movesMade;
            insideItsOwn = watch.insideItsOwn();
            return true;
        }
    }

    private static int[][] copy(int[][] rows) {
        return Arrays.stream(rows).map(int[]::clone).toArray(int[][]::new);
    }

    private static Object read(Searcher searcher, String name) {
        try {
            Field field = Searcher.class.getDeclaredField(name);
            field.setAccessible(true);
            return field.get(searcher);
        } catch (ReflectiveOperationException e) {
            throw new AssertionError(e);
        }
    }

    /** Logs the moves made at the node itself, which are the ones made while no other move is on the board. */
    private static final class MoveLog implements EvaluatorStrategy {
        private final EvaluatorStrategy classical = new ClassicalEvaluator();
        private final List<Integer> moves = new ArrayList<>();
        private int height;

        @Override
        public int evaluate(Board board) {
            return classical.evaluate(board);
        }

        @Override
        public void onMake(Board board, int move, int capturedPiece) {
            if (height++ == 0) {
                moves.add(move);
            }
        }

        @Override
        public void onUnmake() {
            height--;
        }
    }

    /** The node's position, window and depth at ply 9. A constructed node and not a recorded one. */
    private static Node atPlyNine(Node node) {
        return new Node(node.evaluator(), node.rule(), false, node.score(), 0, node.depth(), 9, node.alpha(),
                node.beta(), node.iteration(), node.fen(), node.defences());
    }

    // ---- The node the mate distance closes ----

    /**
     * No score at the node's ply lies inside its window, so the mate distance node bound returns before a move is searched.
     * The drivers above that need a search run such a node with the bounds off, and every other node as configured.
     */
    private static boolean closedByMateDistance(Node node) {
        return Math.max(node.alpha(), -MATE + node.ply()) >= Math.min(node.beta(), MATE - node.ply() - 1);
    }

    private static List<Node> openNodes(Predicate<Node> wanted) {
        return new ArrayList<>(nodes(wanted.and(node -> !closedByMateDistance(node))));
    }

    /** Exactly one recorded node is closed: its window is -99991 to -99990 and the lowest score of ply 12 is -99988. */
    private static Node closedNode() {
        List<Node> closed = nodes(UnprovenMateScoreTest::closedByMateDistance);
        assertEquals(1, closed.size(), "recorded nodes the mate distance closes");
        assertEquals("rBk5/P3P3/1PK5/8/8/8/8/8 b - - 2 56", closed.get(0).fen());
        assertFalse(closed.get(0).proven());
        return closed.get(0);
    }

    // ---- Claims ----

    private static void assertClaimIsProven(Node node, int score) {
        assertTrue(claimIsProven(node, score), () -> "the node returns " + score + " (mated in " + (MATE + score - node.ply())
                + " plies), legal moves refute it: " + node.fen() + " defences " + node.defences());
    }

    /**
     * A mated score below beta says "mated at the latest then" and needs a proof. Every other score claims no mate against
     * the side to move. When the score is alpha itself, its distance comes from another part of the tree, and a mate within
     * {@link #LONGEST_PROOF} plies is asked for. Any other score has to hold at its own distance, however long.
     */
    private static boolean claimIsProven(Node node, int score) {
        if (score > -MATE_RANGE || score >= node.beta()) {
            return true;
        }
        int plies = MATE + score - node.ply();
        return mated(board(node.fen()), score == node.alpha() ? Math.min(plies, LONGEST_PROOF) : plies);
    }

    /**
     * A stored mating score is a claim unless it is an upper bound, a stored mated score unless it is a lower bound. A
     * position the table does not hold claims nothing, since a corrected search may visit other nodes.
     */
    private static void assertTableHoldsNoFalseMate(TranspositionTable table, Board board) {
        long entry = table.probeData(board.getZobristHash());
        if (entry == TranspositionTable.MISS) {
            return;
        }
        int stored = TranspositionTable.scoreOf(entry);
        TTBound bound = TranspositionTable.boundOf(entry);
        int plies = MATE - Math.abs(stored);
        boolean claimsMate = stored >= MATE_RANGE && bound != TTBound.UPPER_BOUND;
        boolean claimsMated = stored <= -MATE_RANGE && bound != TTBound.LOWER_BOUND;
        assertTrue(!claimsMate || mates(board, plies), () -> "the table says the side to move mates in " + plies
                + " plies (" + bound + ", depth " + TranspositionTable.depthOf(entry) + "), legal moves refute it: " + board.toFen());
        assertTrue(!claimsMated || mated(board, plies), () -> "the table says the side to move is mated in " + plies
                + " plies (" + bound + ", depth " + TranspositionTable.depthOf(entry) + "), legal moves refute it: " + board.toFen());
    }

    // ---- Mate by legal moves only ----

    /** The side to move is mated within {@code plies}, whatever it plays. */
    private static boolean mated(Board board, int plies) {
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        if (count == 0) {
            return board.isActiveColorInCheck();
        }
        if (plies < 2) {
            return false;
        }
        for (int i = 0; i < count; i++) {
            board.makeMove(moves[i]);
            boolean lost = mates(board, plies - 1);
            board.unmakeMove();
            if (!lost) {
                return false;
            }
        }
        return true;
    }

    /** The side to move has a move that mates within {@code plies}. */
    private static boolean mates(Board board, int plies) {
        if (plies < 1) {
            return false;
        }
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        for (boolean checks : new boolean[] {true, false}) { // checking moves first, only for speed
            for (int i = 0; i < count && (checks || plies > 1); i++) {
                board.makeMove(moves[i]);
                boolean won = board.isActiveColorInCheck() == checks && mated(board, plies - 1);
                board.unmakeMove();
                if (won) {
                    return true;
                }
            }
        }
        return false;
    }

    // ---- The real search ----

    private static int search(Node node, SearchSwitches switches) {
        return alphaBeta(searcher(node, switches), board(node.fen()), node);
    }

    private static int search(String evaluator, String fen, int depth, int alpha, int beta) {
        Node node = new Node(evaluator, "", true, 0, 0, depth, 1, alpha, beta, depth + 1, fen, "");
        return search(node, SearchSwitches.production());
    }

    private static Searcher searcher(Node node, SearchSwitches switches) {
        Searcher searcher = new Searcher(true, true, true, true, true, true, switches);
        EvaluatorStrategy evaluator = evaluator(node);
        searcher.setEvaluatorStrategy(evaluator);
        evaluator.reset(board(node.fen()));
        return searcher;
    }

    private static EvaluatorStrategy evaluator(Node node) {
        return evaluator(node.evaluator());
    }

    private static EvaluatorStrategy evaluator(String name) {
        return name.equals("CLASSICAL") ? new ClassicalEvaluator() : new NnueEvaluator(Network.EMPYREAN_1);
    }

    private static int alphaBeta(Searcher searcher, Board board, Node node) {
        return alphaBeta(searcher, board, node, () -> false);
    }

    private static int alphaBeta(Searcher searcher, Board board, Node node, BooleanSupplier stop) {
        try {
            Method alphaBeta = Searcher.class.getDeclaredMethod("alphaBeta", Board.class, int.class, int.class, int.class,
                    int.class, BooleanSupplier.class, boolean.class, int.class, int.class, boolean.class);
            alphaBeta.setAccessible(true);
            return (int) alphaBeta.invoke(searcher, board, node.depth(), node.ply(), node.alpha(), node.beta(),
                    stop, false, 0, searcher.getMaxCheckExtensionsForTesting(node.iteration()), false);
        } catch (InvocationTargetException e) {
            throw new AssertionError(node.fen(), e.getCause());
        } catch (ReflectiveOperationException e) {
            throw new AssertionError(e);
        }
    }

    private static final class Network {
        static final NnueNetwork EMPYREAN_1 = load();

        private static NnueNetwork load() {
            try {
                return NnueNetwork.load(Path.of(System.getProperty("basedir", "."), "..", "networks", "empyrean-1",
                        "empyrean-1.nnue"));
            } catch (IOException e) {
                throw new AssertionError(e);
            }
        }
    }

    private static Board board(String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        return board;
    }

    private static int square(String name) {
        return name.charAt(0) - 'a' + 8 * ('8' - name.charAt(1));
    }

    private static String uci(Move move) {
        return "" + (char) ('a' + move.startSquare % 8) + (8 - move.startSquare / 8)
                + (char) ('a' + move.targetSquare % 8) + (8 - move.targetSquare / 8);
    }

    // ---- Recorded nodes ----

    private static Node recorded(String evaluator, String fen) {
        List<Node> found = nodes(n -> !n.proven() && n.evaluator().equals(evaluator) && n.fen().equals(fen));
        assertFalse(found.isEmpty(), fen);
        return found.get(0);
    }

    private static List<Node> nodes(Predicate<Node> wanted) {
        try (BufferedReader in = new BufferedReader(new InputStreamReader(
                UnprovenMateScoreTest.class.getResourceAsStream("/regression/unproven-mated-scores.tsv"),
                StandardCharsets.UTF_8))) {
            return in.lines().skip(1).map(line -> {
                String[] f = line.split("\t");
                return new Node(f[0], f[1], f[2].equals("PROVEN"), Integer.parseInt(f[3]), Integer.parseInt(f[4]),
                        Integer.parseInt(f[5]), Integer.parseInt(f[6]), Integer.parseInt(f[7]), Integer.parseInt(f[8]),
                        Integer.parseInt(f[9]), f[10], f[11]);
            }).filter(wanted).toList();
        } catch (IOException e) {
            throw new AssertionError(e);
        }
    }
}
