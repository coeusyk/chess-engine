package coeusyk.game.chess.core.search;

import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

/**
 * [DEBUG-ply109] Counters for the diagnosis of the ply 109 mate search. Research branch only, never for develop. One
 * thread. This class only counts and prints. The counterfactuals and variants live at the marked places in Searcher and
 * TranspositionTable, each behind its own {@code -Dtrace.*} property: {@code salt} (another table layout), {@code drop}
 * (no store of one key), {@code noiir} (no reduction of one position), {@code norazor} (no razoring at listed positions
 * of the line), {@code mdp} (mate distance pruning), {@code variant} (1 PV and expected cut nodes only, 2 history at
 * the searched depth), {@code d1} (count reductions of evicted positions). With none set the tree is the candidate's,
 * shown by the bench lines of the 31 positions with both evaluators.
 */
public final class Ply109Trace {
    public static boolean on;
    /** Position hashes of the known mating line, mapped to their ply on it. Visits are printed. */
    public static final Map<Long, Integer> line = new HashMap<>();
    public static int lineFromIteration = 99;
    public static int iteration, pass;
    public static boolean rootMateSeen;
    private static final int[] reductionsOnPath = new int[200];
    private static final TreeMap<String, Long> counts = new TreeMap<>();

    private static final int MATE_RANGE = 100_000 - Searcher.MAX_PLY;

    static void add(String key) {
        if (on) counts.merge(String.format("i%02d ", iteration) + key, 1L, Long::sum);
    }

    static void iteration(int depth) {
        iteration = depth;
        pass = 0;
    }

    static void pass() {
        pass++;
        rootMateSeen = false;
    }

    static void node(int ply, int alpha, int beta, boolean quiescence) {
        if (!on) return;
        if (ply > 0 && ply < reductionsOnPath.length) reductionsOnPath[ply] = reductionsOnPath[ply - 1];
        add("calls");
        add("pass " + pass + " calls");
        add((quiescence ? "q" : "ab") + " calls");
        String window = alpha >= MATE_RANGE || beta >= MATE_RANGE ? "mate-positive"
                : alpha <= -MATE_RANGE || beta <= -MATE_RANGE ? "mate-negative" : "ordinary";
        add("window " + window);
        add(rootMateSeen ? "after root mate" : "before root mate");
        add(ply >= 11 ? "ply>=11" : "ply<11");
        add("reductions on path " + Math.min(9, reductionsOnPath[Math.min(ply, reductionsOnPath.length - 1)]));
    }

    static void reduced(int ply) {
        if (!on) return;
        if (ply < reductionsOnPath.length) reductionsOnPath[ply]++;
        add("iir reductions");
    }

    static boolean onLine(long hash) {
        return on && iteration >= lineFromIteration && line.containsKey(hash);
    }

    public static void dump() {
        counts.forEach((k, v) -> System.out.println("count\t" + k + "\t" + v));
        counts.clear();
    }
}
