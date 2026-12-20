package coeusyk.game.chess.core.eval;

import coeusyk.game.chess.core.models.Board;

/**
 * Wraps the handcrafted {@link Evaluator} as an {@link EvaluatorStrategy}.
 * Has no incremental per-ply state, so all lifecycle hooks stay no-op
 * (inherited from the interface).
 */
public class ClassicalEvaluator implements EvaluatorStrategy {

    private static final int EVAL_CACHE_ENTRIES = 1 << 16; // 65,536 entries * 16 B = 1 MiB
    private static final int EVAL_CACHE_MASK = EVAL_CACHE_ENTRIES - 1;

    private final Evaluator evaluator = new Evaluator();
    private final long[] evalCache = new long[2 * EVAL_CACHE_ENTRIES];

    @Override
    public int evaluate(Board board) {
        long key = board.getZobristHash();
        if (key != 0L) {
            int slot = ((int) key & EVAL_CACHE_MASK) << 1;
            if (evalCache[slot] == key) {
                return (int) evalCache[slot + 1];
            }
            int score = evaluator.evaluate(board);
            evalCache[slot] = key;
            evalCache[slot + 1] = score;
            return score;
        }
        return evaluator.evaluate(board);
    }

    /** Resizes the pawn hash table. See {@link Evaluator#setPawnHashSizeMb}. */
    public void setPawnHashSizeMb(int mb) {
        evaluator.setPawnHashSizeMb(mb);
    }

    /** Enables pawn-hash statistics tracking. Resets counters. */
    public void enablePawnHashStats() {
        evaluator.enablePawnHashStats();
    }

    /** Returns the pawn-hash hit rate [0.0, 1.0] since stats were last enabled. */
    public double getPawnHashHitRate() {
        return evaluator.getPawnHashHitRate();
    }
}
