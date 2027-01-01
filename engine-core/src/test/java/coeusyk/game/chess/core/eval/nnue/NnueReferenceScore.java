package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

/**
 * A plain, slow, from-scratch network score for tests: rebuilds both accumulators from the weights with scalar code,
 * counts the pieces itself, picks the bucket from its own formula and evaluates the head in {@code long}. It shares
 * no head arithmetic with {@link NnueEvaluator}, so a wrong bucket, a missing square, a wrong bias scale or a wrong
 * truncation shows up as a difference.
 */
final class NnueReferenceScore {

    private NnueReferenceScore() {
    }

    static int score(NnueNetwork network, Board board) {
        int width = network.hiddenWidth();
        short[] white = rebuild(network, board, Piece.White);
        short[] black = rebuild(network, board, Piece.Black);
        boolean whiteToMove = Piece.isWhite(board.getActiveColor());
        short[] us = whiteToMove ? white : black;
        short[] them = whiteToMove ? black : white;

        int[] pieces = {0};
        FeatureExtractor.forEachPiece(board, (pieceColor, pieceType, square) -> pieces[0]++);
        int bucket = network.outputBuckets() == 1 ? 0 : Math.max(0, Math.min(7, (pieces[0] - 2) / 4));

        boolean squared = network.activation() == NnueNetwork.Activation.SCRELU;
        long qa = network.qa();
        short[] weights = network.outputWeights();
        long sum = 0;
        for (int i = 0; i < width; i++) {
            long a = Math.max(0, Math.min(us[i], qa));
            long b = Math.max(0, Math.min(them[i], qa));
            sum += (squared ? a * a : a) * weights[bucket * 2 * width + i];
            sum += (squared ? b * b : b) * weights[bucket * 2 * width + width + i];
        }
        long numerator = sum + (squared ? (long) network.outputBias(bucket) * qa : network.outputBias(bucket));
        long divisor = (squared ? qa * qa : qa) * network.qb();
        long score = numerator * network.outputScale() / divisor;
        if (network.formatVersion() >= 2) {
            score = Math.max(-30_000L, Math.min(30_000L, score));
        }
        return (int) score;
    }

    static short[] rebuild(NnueNetwork network, Board board, int perspectiveColor) {
        short[] acc = network.ftBiases().clone();
        FeatureExtractor.forEachPiece(board, (pieceColor, pieceType, square) ->
                NnueEvaluator.addFeatureScalar(acc,
                        FeatureExtractor.featureIndex(perspectiveColor, pieceColor, pieceType, square),
                        network.ftWeights()));
        return acc;
    }
}
