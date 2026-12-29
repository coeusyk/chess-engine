package coeusyk.game.chess.core.search;

/** Counters of the search study (SPEC.md). Single threaded, static, never read by the search. */
final class Lab {
    static final int NULL = 0;
    static final int SING = 1;
    static final int LMR = 2;
    static final int LMR_RE = 3;
    static final int PVS_RE = 4;
    static final int KINDS = 5;

    static final int[] open = new int[KINDS];
    static final long[] start = new long[KINDS];
    static final long[] in = new long[KINDS];
    static final long[] n = new long[KINDS];

    static long nullCutMoves, nullFailMoves, singYes, lmrPlies, passes, passFails, aspFailMoves;
    static long ttProbe, ttHit, evals, evalsKnown;
    static long nCut, nCut1, nAll, allChildren, nPv, waste, extPlies;
    static final long[] loopD = new long[25];
    static final long[] childD = new long[25];

    private Lab() {
    }

    static void reset() {
        java.util.Arrays.fill(open, 0);
        java.util.Arrays.fill(start, 0);
        java.util.Arrays.fill(in, 0);
        java.util.Arrays.fill(n, 0);
        java.util.Arrays.fill(loopD, 0);
        java.util.Arrays.fill(childD, 0);
        nullCutMoves = nullFailMoves = singYes = lmrPlies = passes = passFails = aspFailMoves = 0;
        ttProbe = ttHit = evals = evalsKnown = 0;
        nCut = nCut1 = nAll = allChildren = nPv = waste = extPlies = 0;
    }

    static void enter(int kind, long moves) {
        n[kind]++;
        if (open[kind]++ == 0) {
            start[kind] = moves;
        }
    }

    static void leave(int kind, long moves) {
        if (--open[kind] == 0) {
            in[kind] += moves - start[kind];
        }
    }

    static void leaveNull(long moves, boolean cut) {
        if (--open[NULL] == 0) {
            long d = moves - start[NULL];
            in[NULL] += d;
            if (cut) nullCutMoves += d;
            else nullFailMoves += d;
        }
    }

    /**
     * End of a move loop. {@code made} moves were made, the last one from {@code lastStart} on; {@code waste0} and
     * {@code wasteLast} are the values of {@link #waste} at the node's entry and at the start of the last move.
     */
    static void loopEnd(int depth, boolean pv, boolean cut, int made, long loopStart, long lastStart, long waste0,
                        long wasteLast) {
        if (made == 0) return;
        if (pv) nPv++;
        if (cut) {
            nCut++;
            if (made == 1) nCut1++;
            else waste = waste0 + (lastStart - loopStart) + (waste - wasteLast);
        } else if (!pv) {
            int d = Math.min(24, Math.max(0, depth));
            nAll++;
            allChildren += made;
            loopD[d]++;
            childD[d] += made;
        }
    }

    static String json(long mkMain, long mkSing, long mkQs, long callsMain, long callsQs, long ttCut, long rfp,
                       long razor, long nullCut) {
        long moves = mkMain + mkSing + mkQs;
        return "\"moves\":" + moves + ",\"mk_main\":" + mkMain + ",\"mk_sing\":" + mkSing + ",\"mk_pc\":0,\"mk_qs\":" + mkQs
                + ",\"calls_main\":" + callsMain + ",\"calls_qs\":" + callsQs + ",\"evals\":" + evals
                + ",\"evals_known\":" + evalsKnown + ",\"tt_probe\":" + ttProbe + ",\"tt_hit\":" + ttHit + ",\"tt_cut\":" + ttCut
                + ",\"tt_qs_probe\":0,\"tt_qs_hit\":0,\"tt_qs_cut\":0,\"x_rfp\":" + rfp + ",\"x_razor\":" + razor
                + ",\"x_null\":" + nullCut + ",\"x_pc\":0,\"x_mc\":0,\"in_null_cut\":" + nullCutMoves + ",\"in_null_fail\":"
                + nullFailMoves + ",\"in_sing\":" + in[SING] + ",\"in_pc\":0,\"in_lmr\":" + in[LMR] + ",\"in_lmr_re\":" + in[LMR_RE]
                + ",\"in_pvs_re\":" + in[PVS_RE] + ",\"in_asp_fail\":" + aspFailMoves + ",\"n_null\":" + n[NULL] + ",\"n_sing\":"
                + n[SING] + ",\"n_sing_yes\":" + singYes + ",\"n_pc\":0,\"n_lmr\":" + n[LMR] + ",\"lmr_plies\":" + lmrPlies
                + ",\"n_lmr_re\":" + n[LMR_RE] + ",\"n_pvs_re\":" + n[PVS_RE] + ",\"n_pass\":" + passes + ",\"n_pass_fail\":"
                + passFails + ",\"n_cut\":" + nCut + ",\"n_cut1\":" + nCut1 + ",\"n_all\":" + nAll + ",\"all_children\":"
                + allChildren + ",\"n_pv\":" + nPv + ",\"ord_waste\":" + waste + ",\"ext_plies\":" + extPlies
                + ",\"ext_neg\":0,\"loop_d\":" + arr(loopD) + ",\"child_d\":" + arr(childD);
    }

    private static String arr(long[] a) {
        return java.util.Arrays.toString(a).replace(" ", "");
    }
}
