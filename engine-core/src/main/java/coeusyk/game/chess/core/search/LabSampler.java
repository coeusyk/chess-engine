package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/** Lab only, never merged: a reservoir of search decisions, at most k per rule and depth for one root position. */
final class LabSampler {
    static final int RFP = 0, RAZOR = 1, NMP = 2, FUT = 3, LMP = 4, SEE = 5, LMR = 6, CTL_MOVE = 7,
            CTL_HIGH = 8, CTL_LOW = 9;
    static final String[] NAMES = {"rfp", "razor", "nmp", "fut", "lmp", "see", "lmr", "ctl_move", "ctl_high", "ctl_low"};
    private static final int DEPTHS = 32;

    record Sample(int rule, int depth, int ply, int alpha, int beta, int eval, int extUsed, int maxExt,
                  boolean prevNull, int prevEval, int move, double weight, String fen) {
    }

    static Sample deeper(Sample s, int plies) {
        return new Sample(s.rule(), s.depth() + plies, s.ply(), s.alpha(), s.beta(), s.eval(), s.extUsed(), s.maxExt(),
                s.prevNull(), s.prevEval(), s.move(), s.weight(), s.fen());
    }

    static boolean isMoveRule(int rule) {
        return rule >= FUT && rule <= CTL_MOVE;
    }

    private final int k;
    private final int maxDepth;
    private final Random random;
    private final long[] seen = new long[NAMES.length * DEPTHS];
    private final Sample[][] kept;

    LabSampler(int k, int maxDepth, long seed) {
        this.k = k;
        this.maxDepth = Math.min(maxDepth, DEPTHS - 1);
        this.random = new Random(seed);
        this.kept = new Sample[NAMES.length * DEPTHS][k];
    }

    void add(int rule, Board board, int depth, int ply, int alpha, int beta, int eval, int extUsed, int maxExt,
             boolean prevNull, int prevEval, int move) {
        if (depth < 1 || depth > maxDepth) {
            return;
        }
        int key = rule * DEPTHS + depth;
        long n = ++seen[key];
        int slot;
        if (n <= k) {
            slot = (int) n - 1;
        } else {
            long r = (long) (random.nextDouble() * n);
            if (r >= k) {
                return;
            }
            slot = (int) r;
        }
        kept[key][slot] = new Sample(rule, depth, ply, alpha, beta, eval, extUsed, maxExt, prevNull, prevEval, move,
                0.0, board.toFen());
    }

    /** One tab separated line per kept decision. The weight is the number of decisions the sample stands for. */
    List<String> lines(int position) {
        List<String> out = new ArrayList<>();
        for (int key = 0; key < kept.length; key++) {
            long n = Math.min(seen[key], k);
            for (int i = 0; i < n; i++) {
                Sample s = kept[key][i];
                out.add(position + "\t" + s.rule() + "\t" + s.depth() + "\t" + s.ply() + "\t" + s.alpha() + "\t"
                        + s.beta() + "\t" + s.eval() + "\t" + s.extUsed() + "\t" + s.maxExt() + "\t"
                        + (s.prevNull() ? 1 : 0) + "\t" + s.prevEval() + "\t" + s.move() + "\t"
                        + ((double) seen[key] / n) + "\t" + s.fen());
            }
        }
        return out;
    }

    static Sample parse(String[] f) {
        return new Sample(Integer.parseInt(f[1]), Integer.parseInt(f[2]), Integer.parseInt(f[3]),
                Integer.parseInt(f[4]), Integer.parseInt(f[5]), Integer.parseInt(f[6]), Integer.parseInt(f[7]),
                Integer.parseInt(f[8]), f[9].equals("1"), Integer.parseInt(f[10]), Integer.parseInt(f[11]),
                Double.parseDouble(f[12]), f[13]);
    }
}
