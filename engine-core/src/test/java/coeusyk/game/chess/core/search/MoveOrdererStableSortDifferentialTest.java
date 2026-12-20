package coeusyk.game.chess.core.search;

import org.junit.jupiter.api.Test;

import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;

class MoveOrdererStableSortDifferentialTest {

    @Test
    void threeWayStablePartitionMatchesReferenceInsertionSort() {
        MoveOrderer orderer = new MoveOrderer();
        Random rng = new Random(20261220L);
        for (int trial = 0; trial < 10_000; trial++) {
            int n = rng.nextInt(65);
            int[] moves = new int[n];
            int[] scores = new int[n];
            for (int i = 0; i < n; i++) {
                moves[i] = i + 1000; // unique IDs verify stability of ties
                int bucket = rng.nextInt(5);
                scores[i] = switch (bucket) {
                    case 0, 1 -> 0;
                    case 2 -> rng.nextInt(10) - 5; // small ties around zero
                    case 3 -> rng.nextInt(2_000_001); // positive captures/killers/TT
                    default -> -(1 + rng.nextInt(150_000)); // negative history/losing captures
                };
            }
            int[] refMoves = moves.clone();
            int[] refScores = scores.clone();
            referenceInsertionSort(refMoves, refScores, n);

            orderer.sortStableDescending(moves, scores, n);

            assertArrayEquals(refScores, scores, "scores trial=" + trial);
            assertArrayEquals(refMoves, moves, "moves (stability) trial=" + trial);
        }
    }

    private static void referenceInsertionSort(int[] moves, int[] scores, int count) {
        for (int i = 1; i < count; i++) {
            int score = scores[i];
            int move = moves[i];
            int j = i - 1;
            while (j >= 0 && scores[j] < score) {
                scores[j + 1] = scores[j];
                moves[j + 1] = moves[j];
                j--;
            }
            scores[j + 1] = score;
            moves[j + 1] = move;
        }
    }
}
