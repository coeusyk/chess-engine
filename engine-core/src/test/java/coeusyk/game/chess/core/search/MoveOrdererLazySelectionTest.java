package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The lazy selection (scoreMoves, then selectNext once per index) must hand the search the same move at every
 * index, with the same score in the same slot, as the stable insertion sort of orderMoves. Equal scores are
 * common (every unscored quiet is 0), so the tie order is what this test mostly pins down.
 */
class MoveOrdererLazySelectionTest {

    private static final String[] FENS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
            "4k3/5p2/4p3/7q/5N2/8/8/4K3 w - - 0 1",
            "r1bq1rk1/pp2ppbp/2np1np1/8/3NP3/2N1BP2/PPPQ2PP/R3KB1R b KQ - 2 9",
            "2rq1rk1/pp1bppbp/3p1np1/8/2PNP3/2N1B3/PP2BPPP/R2Q1RK1 w - - 0 11",
            "8/8/4k3/8/2p5/8/B2P2K1/8 w - - 0 1"
    };

    @Test
    void lazySequenceEqualsInsertionSortMoveByMoveAndScoreByScore() {
        Random rng = new Random(0x5E1EC7L);
        int positionsChecked = 0;
        int tiedPositions = 0;

        for (String fen : FENS) {
            Board board = new Board(fen);
            board.setSearchMode(true);
            int played = 0;
            for (int step = 0; step < 60; step++) {
                int[] legal = new int[256];
                int count = MovesGenerator.generate(board, legal);
                if (count == 0) {
                    break;
                }

                int ply = rng.nextInt(4);
                int[][] killers = new int[128][2];
                int[][] history = new QuietHistory().table();
                randomState(rng, legal, count, killers, history);
                int ttMove = rng.nextInt(3) == 0 ? Move.NONE : legal[rng.nextInt(count)];

                int[] expectedMoves = java.util.Arrays.copyOf(legal, 256);
                MoveOrderer reference = new MoveOrderer();
                reference.orderMoves(board, expectedMoves, count, ply, ttMove, killers, history);
                int[] expectedScores = java.util.Arrays.copyOf(reference.scoringBufferForPly(ply), 256);

                int[] lazyMoves = java.util.Arrays.copyOf(legal, 256);
                MoveOrderer lazy = new MoveOrderer();
                lazy.scoreMoves(board, lazyMoves, count, ply, ttMove, killers, history);
                int[] lazyScores = lazy.scoringBufferForPly(ply);
                for (int i = 0; i < count; i++) {
                    lazy.selectNext(lazyMoves, count, ply, i);
                    assertEquals(expectedMoves[i], lazyMoves[i], fen + " step " + step + " move index " + i);
                    if (count > 1) {
                        assertEquals(expectedScores[i], lazyScores[i], fen + " step " + step + " score index " + i);
                    }
                }

                // The full sort entry point the singularity search uses must agree as well.
                int[] sortedMoves = java.util.Arrays.copyOf(legal, 256);
                MoveOrderer full = new MoveOrderer();
                full.scoreMoves(board, sortedMoves, count, ply, ttMove, killers, history);
                full.sortAll(sortedMoves, count, ply);
                for (int i = 0; i < count; i++) {
                    assertEquals(expectedMoves[i], sortedMoves[i], fen + " step " + step + " sortAll index " + i);
                }

                if (hasTie(expectedScores, count)) {
                    tiedPositions++;
                }
                positionsChecked++;

                board.makeMove(legal[rng.nextInt(count)]);
                played++;
            }
            assertTrue(played > 0, "no moves were played from " + fen);
        }

        assertTrue(positionsChecked > 300, "too few positions covered: " + positionsChecked);
        assertTrue(tiedPositions > positionsChecked / 2, "ties must be common, got " + tiedPositions);
    }

    @Test
    void lowerIndicesAreNotDisturbedByLaterSelections() {
        Board board = new Board("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");
        board.setSearchMode(true);
        int[] moves = new int[256];
        int count = MovesGenerator.generate(board, moves);
        MoveOrderer orderer = new MoveOrderer();
        int[][] killers = new int[128][2];
        int[][] history = new QuietHistory().table();
        orderer.scoreMoves(board, moves, count, 0, Move.NONE, killers, history);
        int[] scores = orderer.scoringBufferForPly(0);

        int[] taken = new int[count];
        int[] takenScores = new int[count];
        for (int i = 0; i < count; i++) {
            orderer.selectNext(moves, count, 0, i);
            taken[i] = moves[i];
            takenScores[i] = scores[i];
            for (int j = 0; j <= i; j++) {
                assertEquals(taken[j], moves[j]);
                assertEquals(takenScores[j], scores[j]);
            }
        }
    }

    private static void randomState(Random rng, int[] legal, int count, int[][] killers, int[][] history) {
        // Small value ranges on purpose, so that many quiets tie on score.
        int range = 1 + rng.nextInt(4);
        for (int[] row : history) {
            for (int sq = 0; sq < row.length; sq++) {
                row[sq] = rng.nextInt(3) == 0 ? rng.nextInt(range) : 0;
            }
        }
        for (int[] pair : killers) {
            pair[0] = rng.nextBoolean() ? legal[rng.nextInt(count)] : Move.NONE;
            pair[1] = rng.nextBoolean() ? legal[rng.nextInt(count)] : Move.NONE;
        }
    }

    private static boolean hasTie(int[] sortedScores, int count) {
        for (int i = 1; i < count; i++) {
            if (sortedScores[i] == sortedScores[i - 1]) {
                return true;
            }
        }
        return false;
    }
}
