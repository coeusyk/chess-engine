package coeusyk.game.chess.core.search;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.TreeMap;

/**
 * Lab instrument, never merged. Records the whole call tree of one search (every alphaBeta and quiescence entry) and,
 * when the search ends, accounts for each entry by cause. It reads the search and never steers it, with one declared
 * exception: the ordering oracle. A search of the same root as the previous one tries, at each node, the move that cut
 * there last time first. One thread only. On with -Dlab.trace=true (the engine refuses unknown -Dvex names).
 */
final class TreeTrace {
    static final boolean ON = Boolean.getBoolean("lab.trace");

    static final byte ROOT_FIRST = 1, ROOT_ZW = 2, ROOT_RE = 3, LMR = 4, LMR_FULL = 5, FULL_RE = 6, FIRST = 7, ZW = 8,
            NULL = 9, SING = 10, HORIZON = 11, RAZOR = 12, QMOVE = 13;
    static final byte X_MOVES = 0, X_ABORT = 1, X_DRAW = 2, X_TT = 3, X_TB = 4, X_RFP = 5, X_RAZOR = 6, X_NULL = 7,
            X_TERMINAL = 8, X_STANDPAT = 9, X_QDELTA = 10, X_QNOMOVE = 11, X_QCAP = 12, X_HORIZON = 13;
    static final byte K_TT = 1, K_CAPTURE = 2, K_KILLER = 3, K_QUIET = 4, K_PROMO = 5;
    private static final String[] XNAME = {"moves", "abort", "draw", "tt", "tb", "rfp", "razor", "nullcut",
            "terminal", "standpat", "qdelta", "qnomove", "qcap", "horizon"};
    private static final String[] KNAME = {"none", "tt", "capture", "killer", "quiet", "promo"};
    private static final String[] TNAME = {"PV", "CUT", "ALL"};

    private static final int F_Q = 1, F_PV = 2, F_SINGULAR = 4, F_TTMOVE = 8, F_INCHECK = 16, F_HIGH = 32,
            F_LOW = 64, F_FAILEDPASS = 128, F_QTT = 256;

    // Waste and descriptive classes, in the priority of the exclusive partition.
    private static final String[] CLASS = {"asp", "order", "nullfail", "redrep", "pvre", "singNot", "singIs",
            "razorfail", "qrepeat", "lateqFull", "lateqLmr", "allLate4", "allLate12", "oldIter", "qtt"};
    private static final int C_ASP = 0, C_ORDER = 1, C_NULL = 2, C_REDREP = 3, C_PVRE = 4, C_SINGNOT = 5,
            C_SINGIS = 6, C_RAZOR = 7, C_QREP = 8, C_LQFULL = 9, C_LQLMR = 10, C_ALL4 = 11, C_ALL12 = 12,
            C_OLD = 13, C_QTT = 14;
    private static final int EXCLUSIVE = 9; // classes below this form the exclusive partition and the union

    private static final int CAP = ON ? Integer.getInteger("lab.trace.cap", 9_000_000) : 0;
    private static final int[] parent = new int[CAP];
    private static final long[] key = new long[CAP];
    private static final byte[] edge = new byte[CAP], xkind = new byte[CAP], depth = new byte[CAP],
            kind = new byte[CAP], iter = new byte[CAP], cutKind = new byte[CAP];
    private static final short[] mi = new short[CAP], cutMi = new short[CAP], legal = new short[CAP];
    private static final int[] flags = new int[CAP];

    private static int n, top = -1, overflow;
    private static byte pEdge, pKind, iterDepth;
    private static int pMi;
    private static long lastRoot;
    private static int pass, failedPasses, oracleUsed, oracleCutFirst;
    private static HashMap<Long, Integer> known = new HashMap<>(), found = new HashMap<>();

    // Which perfect mechanisms the later passes of one root are given: "order", "asp", "null".
    private static final String ORACLE = System.getProperty("lab.oracle", "order");
    private static final boolean ORDER_ON = ORACLE.contains("order"), ASP_ON = ORACLE.contains("asp"),
            NULL_ON = ORACLE.contains("null");
    private static final Map<Integer, Integer> scoresKnown = new HashMap<>(), scoresFound = new TreeMap<>();
    private static final java.util.Set<Long> nullKnown = new HashSet<>(), nullFound = new HashSet<>();
    private static int nullSkipped;

    /** The centre of the aspiration window: with the oracle, the score the same depth ended with last pass. */
    static int centre(int d, int previous) {
        return ON && ASP_ON ? scoresKnown.getOrDefault(d, previous) : previous;
    }

    static void score(int d, int s) {
        scoresFound.put(d, s);
    }

    private static long nullKey(long zobrist, int d) {
        return zobrist ^ (d * 0x9E3779B97F4A7C15L);
    }

    /** With the oracle, no null move where the same node tried one last pass and it did not cut. */
    static boolean skipNull(long zobrist, int d) {
        if (!NULL_ON || !nullKnown.contains(nullKey(zobrist, d))) return false;
        nullSkipped++;
        return true;
    }

    static void nullFailed(long zobrist, int d) {
        nullFound.add(nullKey(zobrist, d));
    }

    // "late": hindsight pruning of late quiets. "lateDeep": the same, only at depth 4 and above.
    private static final boolean LATE_ON = ORACLE.contains("late"), LATE_DEEP = ORACLE.contains("lateDeep");
    private static final java.util.Set<Long> seenKnown = new HashSet<>(), seenFound = new HashSet<>(),
            usefulKnown = new HashSet<>(), usefulFound = new HashSet<>();
    private static int lateSkipped;

    private static long moveKey(long zobrist, int move) {
        return zobrist ^ (move * 0xC2B2AE3D27D4EB4FL);
    }

    static void seen(long zobrist) {
        seenFound.add(zobrist);
    }

    static void useful(long zobrist, int move) {
        usefulFound.add(moveKey(zobrist, move));
    }

    /** With the oracle: the node was searched last pass and this move never raised alpha there. */
    static boolean skipLate(long zobrist, int move, int d) {
        if (!LATE_ON || (LATE_DEEP && d < 4) || !seenKnown.contains(zobrist)
                || usefulKnown.contains(moveKey(zobrist, move))) {
            return false;
        }
        lateSkipped++;
        return true;
    }

    /** The quiescence node has a table entry whose bound would have answered it. */
    static void qttCut() {
        if (top >= 0) flags[top] |= F_QTT;
    }

    static void begin(long rootKey) {
        if (!ON) return;
        if (rootKey == lastRoot) {
            seenKnown.addAll(seenFound);
            usefulKnown.addAll(usefulFound);
        } else {
            seenKnown.clear();
            usefulKnown.clear();
        }
        seenFound.clear();
        usefulFound.clear();
        lateSkipped = 0;
        if (rootKey == lastRoot) {
            known.putAll(found);
            scoresKnown.putAll(scoresFound);
            nullKnown.addAll(nullFound);
            pass++;
        } else {
            known.clear();
            scoresKnown.clear();
            nullKnown.clear();
            pass = 1;
        }
        scoresFound.clear();
        nullFound.clear();
        nullSkipped = 0;
        found.clear();
        lastRoot = rootKey;
        n = 0;
        top = -1;
        overflow = 0;
        failedPasses = 0;
        oracleUsed = 0;
        oracleCutFirst = 0;
    }

    static void rootDepth(int d) {
        iterDepth = (byte) d;
    }

    static int mark() {
        return n;
    }

    static void failedPass(int from) {
        failedPasses++;
        for (int i = from; i < n; i++) {
            if (parent[i] < 0) flags[i] |= F_FAILEDPASS;
        }
    }

    static void edge(byte type, byte moveKind, int moveIndex) {
        pEdge = type;
        pKind = moveKind;
        pMi = moveIndex;
    }

    static int enter(long zobrist, int d, int alpha, int beta, boolean q) {
        if (n >= CAP) {
            overflow++;
            return -1;
        }
        int i = n++;
        parent[i] = top;
        key[i] = zobrist;
        edge[i] = pEdge;
        kind[i] = pKind;
        mi[i] = (short) pMi;
        depth[i] = (byte) Math.max(0, d);
        iter[i] = iterDepth;
        xkind[i] = X_MOVES;
        cutMi[i] = -1;
        cutKind[i] = 0;
        legal[i] = 0;
        flags[i] = (q ? F_Q : 0) | (beta - alpha > 1 ? F_PV : 0);
        top = i;
        return i;
    }

    static void leave(int i, int score, int alpha, int beta) {
        if (i < 0) return;
        if (score >= beta) flags[i] |= F_HIGH;
        else if (score <= alpha) flags[i] |= F_LOW;
        top = parent[i];
    }

    static void exit(byte x) {
        if (top >= 0) xkind[top] = x;
    }

    static void nodeDepth(int d, boolean inCheck) {
        if (top < 0) return;
        depth[top] = (byte) Math.max(0, d);
        if (inCheck) flags[top] |= F_INCHECK;
    }

    /** Records the move list of the node and applies the ordering oracle. */
    static void moves(long zobrist, int[] moves, int[] scores, int count, int ttMove) {
        if (top < 0) return;
        legal[top] = (short) count;
        for (int i = 0; i < count; i++) {
            if (moves[i] == ttMove) flags[top] |= F_TTMOVE;
        }
        Integer m = !ORDER_ON || known.isEmpty() ? null : known.get(zobrist);
        if (m == null) return;
        for (int i = 0; i < count; i++) {
            if (moves[i] == m) {
                int s = scores == null ? 0 : scores[i];
                System.arraycopy(moves, 0, moves, 1, i);
                moves[0] = m;
                if (scores != null && count > 1) {
                    System.arraycopy(scores, 0, scores, 1, i);
                    scores[0] = s;
                }
                oracleUsed++;
                return;
            }
        }
    }

    static void cut(long zobrist, int move, int moveIndex, byte moveKind) {
        if (top < 0) return;
        cutMi[top] = (short) moveIndex;
        cutKind[top] = moveKind;
        Integer before = known.get(zobrist);
        if (before != null && before == move && moveIndex == 0) oracleCutFirst++;
        found.put(zobrist, move);
    }

    static void singular(boolean isSingular) {
        if (top >= 0 && isSingular) flags[top] |= F_SINGULAR;
    }

    // ---- accounting ----

    private static final Map<String, Long> out = new TreeMap<>();

    private static void add(String k, long v) {
        out.merge(k, v, Long::sum);
    }

    private static String dk(int i) {
        if ((flags[i] & F_Q) != 0) return "q";
        int d = depth[i];
        return d >= 9 ? "9" : Integer.toString(d);
    }

    private static String pos(int m) {
        return m == 0 ? "0" : m == 1 ? "1" : m == 2 ? "2" : m <= 4 ? "3-4" : m <= 8 ? "5-8" : m <= 16 ? "9-16" : "17+";
    }

    private static boolean moveLoop(byte e) {
        return e == LMR || e == LMR_FULL || e == FULL_RE || e == FIRST || e == ZW;
    }

    static void finish() {
        if (!ON) return;
        out.clear();
        int lastIter = iterDepth;
        byte[] type = new byte[n];
        int[] bits = new int[n];
        int[] size = new int[n];
        int[] lastChild = new int[n];
        int[] searched = new int[n];
        short[] prevMi = new short[n];
        boolean[] repeated = new boolean[n];
        HashSet<Long> seenQ = new HashSet<>();
        java.util.Arrays.fill(lastChild, -1);
        java.util.Arrays.fill(prevMi, (short) -1);

        for (int i = 0; i < n; i++) {
            int p = parent[i];
            byte e = edge[i];
            int pt = p < 0 ? 0 : type[p];
            int t;
            if (e == ROOT_FIRST || e == ROOT_RE || e == FULL_RE) t = 0;
            else if (e == ROOT_ZW) t = 1;
            else if (e == HORIZON || e == RAZOR) t = pt;
            else if (e == NULL) t = 2;
            else if ((e == FIRST || (e == QMOVE && mi[i] == 0)) && pt == 0) t = 0;
            else t = pt == 1 ? 2 : 1;
            type[i] = (byte) t;

            boolean q = (flags[i] & F_Q) != 0;
            if (q && !seenQ.add(key[i])) repeated[i] = true;

            int b = 0;
            if ((flags[i] & F_FAILEDPASS) != 0) b |= 1 << C_ASP;
            if (iter[i] != lastIter && p < 0) b |= 1 << C_OLD;
            if (p >= 0) {
                if (e == NULL && xkind[p] != X_NULL) b |= 1 << C_NULL;
                if (e == SING) b |= 1 << ((flags[p] & F_SINGULAR) != 0 ? C_SINGIS : C_SINGNOT);
                if (e == RAZOR && xkind[p] != X_RAZOR) b |= 1 << C_RAZOR;
                if (repeated[p]) b |= 1 << C_QREP;
                if (e == QMOVE && (flags[p] & F_QTT) != 0) b |= 1 << C_QTT;
                if (moveLoop(e)) {
                    if (cutMi[p] >= 0 && mi[i] < cutMi[p]) b |= 1 << C_ORDER;
                    // The child failing high means the move did not raise alpha at the parent.
                    boolean useless = (flags[i] & F_HIGH) != 0;
                    boolean quiet = kind[i] == K_QUIET || kind[i] == K_KILLER || kind[i] == K_TT;
                    if (e == ZW && quiet && mi[i] >= 4 && useless) b |= 1 << C_LQFULL;
                    if (e == LMR && useless) b |= 1 << C_LQLMR;
                    if (type[p] == 2 && mi[i] >= 4) b |= 1 << C_ALL4;
                    if (type[p] == 2 && mi[i] >= 12) b |= 1 << C_ALL12;
                    if (prevMi[p] != mi[i]) {
                        searched[p]++;
                        prevMi[p] = mi[i];
                    }
                }
            }
            bits[i] |= b;
            int prev = p < 0 ? -1 : lastChild[p];
            if (p >= 0) lastChild[p] = i;
            if (e == LMR_FULL && prev >= 0) bits[prev] |= 1 << C_REDREP;
            if (e == FULL_RE && prev >= 0) bits[prev] |= 1 << C_PVRE;
        }
        // Root children have no parent index, so a root re-search marks the call before it here.
        int previousRoot = -1;
        for (int i = 0; i < n; i++) {
            if (parent[i] >= 0) continue;
            if (edge[i] == ROOT_RE && previousRoot >= 0) bits[previousRoot] |= 1 << C_PVRE;
            previousRoot = i;
        }

        for (int i = n - 1; i >= 0; i--) {
            size[i]++;
            if (parent[i] >= 0) size[parent[i]] += size[i];
        }

        int[] mask = new int[n];
        byte[] first = new byte[n];
        for (int i = 0; i < n; i++) {
            int p = parent[i];
            int above = p < 0 ? 0 : mask[p];
            mask[i] = above | bits[i];
            int f = p < 0 ? -1 : first[p];
            if (f < 0) {
                for (int c = 0; c < EXCLUSIVE; c++) {
                    if ((bits[i] & (1 << c)) != 0) {
                        f = c;
                        break;
                    }
                }
            }
            first[i] = (byte) f;

            boolean q = (flags[i] & F_Q) != 0;
            String tn = TNAME[type[i]];
            String d = dk(i);
            add("tot", 1);
            add(q ? "q" : "ab", 1);
            add("type." + tn + ".d" + d, 1);
            add("excl." + (f < 0 ? "rest" : CLASS[f]), 1);
            add("excl." + (f < 0 ? "rest" : CLASS[f]) + "." + tn + ".d" + d, 1);
            if ((mask[i] & ((1 << EXCLUSIVE) - 1) & ~(1 << C_SINGIS)) != 0) add("waste", 1);
            for (int c = 0; c < CLASS.length; c++) {
                if ((mask[i] & (1 << c)) != 0) add("incl." + CLASS[c], 1);
            }
            // Topmost edge of each class: its subtree, by the depth of the node that made the decision.
            int fresh = bits[i] & ~above;
            if (fresh != 0) {
                String pd = p < 0 ? "root" : dk(p);
                for (int c = 0; c < CLASS.length; c++) {
                    if ((fresh & (1 << c)) == 0) continue;
                    add("top." + CLASS[c] + ".d" + pd, size[i]);
                    add("topn." + CLASS[c] + ".d" + pd, 1);
                }
                if ((fresh & (1 << C_ORDER)) != 0) {
                    String tt = (flags[p] & F_TTMOVE) != 0 ? "ttmove" : "nott";
                    add("order.tt." + tt, size[i]);
                    add("order.cutkind." + KNAME[cutKind[p]], size[i]);
                    add("order.cutpos." + pos(cutMi[p]), size[i]);
                    add("order.cross." + tt + "." + KNAME[cutKind[p]] + "." + pos(cutMi[p]), size[i]);
                    add("order.wastedkind." + KNAME[kind[i]], size[i]);
                    add("order.type." + TNAME[type[p]], size[i]);
                }
            }
            if (p >= 0 && moveLoop(edge[i]) && type[p] == 2) add("allmi.d" + dk(p) + ".m" + pos(mi[i]), size[i]);

            if (q) {
                add("qx." + XNAME[xkind[i]], 1);
                if (size[i] == 1) add("q.leaf", 1);
                if ((flags[i] & F_INCHECK) != 0) add("q.incheck", 1);
                if (edge[i] == HORIZON) add("q.fromHorizon", 1);
                if (repeated[i]) {
                    add("q.repeat", 1);
                    if (size[i] == 1) add("q.repeatLeaf", 1);
                }
                continue;
            }
            add("x." + tn + "." + XNAME[xkind[i]], 1);
            add("xd.d" + d + "." + XNAME[xkind[i]], 1);
            if (xkind[i] == X_MOVES && legal[i] > 0) {
                boolean high = cutMi[i] >= 0, pv = (flags[i] & F_PV) != 0;
                String o = high ? "high" : pv ? "pv" : "low";
                add("node." + o + ".d" + d, 1);
                add("node." + o + ".d" + d + ".legal", legal[i]);
                add("node." + o + ".d" + d + ".searched", searched[i]);
                add("node." + o + ".d" + d + ".entries", size[i] - 1);
                add("expected." + tn + "." + o, 1);
                if (high) {
                    add("cut.pos." + pos(cutMi[i]), 1);
                    add("cut.kind." + KNAME[cutKind[i]], 1);
                    add("cut.d" + d + ".n", 1);
                    if (cutMi[i] == 0) add("cut.d" + d + ".first", 1);
                    add("cut.tt." + ((flags[i] & F_TTMOVE) != 0 ? "ttmove" : "nott") + ".n", 1);
                    if (cutMi[i] == 0) add("cut.tt." + ((flags[i] & F_TTMOVE) != 0 ? "ttmove" : "nott") + ".first", 1);
                }
            }
        }
        out.put("overflow", (long) overflow);
        out.put("failedPasses", (long) failedPasses);
        out.put("oracleUsed", (long) oracleUsed);
        out.put("oracleCutFirst", (long) oracleCutFirst);
        out.put("iterations", (long) lastIter);
        out.put("pass", (long) pass);
        out.put("nullSkipped", (long) nullSkipped);
        out.put("lateSkipped", (long) lateSkipped);
        for (Map.Entry<Integer, Integer> en : scoresFound.entrySet()) out.put("score." + en.getKey(), (long) en.getValue());

        StringBuilder s = new StringBuilder("info string trace {");
        boolean comma = false;
        for (Map.Entry<String, Long> en : out.entrySet()) {
            if (comma) s.append(',');
            comma = true;
            s.append('"').append(en.getKey()).append("\":").append(en.getValue());
        }
        System.out.println(s.append('}'));
        System.out.flush();
    }
}
