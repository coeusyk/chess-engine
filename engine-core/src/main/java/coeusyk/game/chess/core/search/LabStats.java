package coeusyk.game.chess.core.search;

import java.util.Arrays;

/**
 * Lab only, never merged. A read-only shadow memory of one search (what a table that never forgot anything would
 * know), counters of repeated work, and the switches of the counterfactuals. One search thread only.
 */
final class LabStats {
    static final boolean STATS = Boolean.getBoolean("lab.stats");
    static final boolean QPROBE = Boolean.getBoolean("lab.qprobe");
    private static final String STORE = System.getProperty("lab.store", "");
    static final boolean STORE_RFP = STORE.contains("rfp");
    static final boolean STORE_RAZOR = STORE.contains("razor");
    static final boolean STORE_NMP = STORE.contains("nmp");
    /** "keep": a fail low stores the entry's old move if there is one. "none": it stores the old move or no move. */
    private static final String FAILLOW = System.getProperty("lab.faillow", "");
    static final boolean FAILLOW_KEEP = FAILLOW.equals("keep"), FAILLOW_NONE = FAILLOW.equals("none");
    /** The table's bound replaces the static value in the pruning gates when it is the tighter of the two. */
    static final boolean TTEVAL = Boolean.getBoolean("lab.tteval");
    /** A failed aspiration pass is widened from the score it returned, three times before the full window. */
    static final boolean ASP_SCORE = Boolean.getBoolean("lab.aspscore");

    // table move by the bound of the entry it came from (0 exact, 1 lower, 2 upper, 3 no table move), non-PV nodes:
    // nodes, fail highs, fail highs on the first move, calls
    private static final long[][][] tmb = new long[4][13][4];
    private static final long[][] pvb = new long[4][2];
    private static long upperStores, upperHadMove, upperChangedMove;
    private static final int[] fBound = new int[4096];

    static final int OTHER = 0, STORED = 1, RFP = 2, RAZOR = 3, NMP = 4, TTCUT = 5;
    private static final int MATE = Searcher.MATE_SCORE - Searcher.MAX_PLY;

    static long calls;
    private static long evals, evalRepeat, mainEvals, mainEvalTtHit;
    private static final StringBuilder depthCalls = new StringBuilder();
    private static final StringBuilder asp = new StringBuilder();
    private static int iteration = 1;

    // shadow memory, open addressing
    private static final int BITS = 23, CAP = 1 << BITS;
    private static long[] keys;
    private static byte[] visD, visK, stD, loD, upD, seen, pvIt;
    private static int[] loS, upS, qLo, qUp, pvMove;
    private static int used, dropped;

    // categories of a probed alphaBeta node
    private static final String[] CAT = {"ttcut", "new", "shallow_gone", "shallow1", "shallow2", "shallow3",
            "rep_bound", "rep_pv", "rep_mate", "rep_fifty", "rep_replaced_gone", "rep_replaced_shallower",
            "rep_unstored_rfp", "rep_unstored_razor", "rep_unstored_nmp", "rep_unstored_other"};
    private static final int DB = 13;
    private static final long[][][] main = new long[CAT.length][2][DB];
    private static final long[] repSub = new long[CAT.length], wouldSub = new long[CAT.length];
    private static long abEntries, qEntries;

    // table move: kind (0 PV, 1 cut, 2 all), depth, has move
    private static final long[][][] tmN = new long[3][DB][2], tmCalls = new long[3][DB][2], tmFirst = new long[3][DB][2];
    private static final double[][][] tmLog = new double[3][DB][2];
    private static long pvSame, pvDiff, pvTtBest, pvTtOther, pvNoTt;

    // quiescence
    private static final long[] q = new long[14];
    private static long qTtSub, qAnySub;

    // frames
    private static final int F = 4096;
    private static int sp, inRep, inWould;
    private static final int[] fSlot = new int[F], fD = new int[F], fA = new int[F], fB = new int[F], fCat = new int[F],
            fFlag = new int[F], fTtMove = new int[F], fExit = new int[F], fBest = new int[F], fCutIdx = new int[F];
    private static final long[] fCalls = new long[F];
    private static int qsp, qInTt, qInAny;
    private static final int[] gSlot = new int[F], gA = new int[F], gB = new int[F], gFlag = new int[F];
    private static final long[] gCalls = new long[F];

    static void reset() {
        calls = evals = evalRepeat = mainEvals = mainEvalTtHit = abEntries = qEntries = 0;
        depthCalls.setLength(0);
        asp.setLength(0);
        iteration = 1;
        if (!STATS) {
            return;
        }
        if (keys == null) {
            keys = new long[CAP];
            visD = new byte[CAP];
            visK = new byte[CAP];
            stD = new byte[CAP];
            loD = new byte[CAP];
            upD = new byte[CAP];
            seen = new byte[CAP];
            pvIt = new byte[CAP];
            loS = new int[CAP];
            upS = new int[CAP];
            qLo = new int[CAP];
            qUp = new int[CAP];
            pvMove = new int[CAP];
        }
        Arrays.fill(keys, 0L);
        used = dropped = 0;
        for (long[][] a : main) for (long[] b : a) Arrays.fill(b, 0);
        Arrays.fill(repSub, 0);
        Arrays.fill(wouldSub, 0);
        for (int k = 0; k < 3; k++) {
            for (int d = 0; d < DB; d++) {
                Arrays.fill(tmN[k][d], 0);
                Arrays.fill(tmCalls[k][d], 0);
                Arrays.fill(tmFirst[k][d], 0);
                Arrays.fill(tmLog[k][d], 0);
            }
        }
        pvSame = pvDiff = pvTtBest = pvTtOther = pvNoTt = 0;
        for (long[][] a : tmb) for (long[] b : a) Arrays.fill(b, 0);
        for (long[] a : pvb) Arrays.fill(a, 0);
        upperStores = upperHadMove = upperChangedMove = 0;
        Arrays.fill(q, 0);
        qTtSub = qAnySub = 0;
        sp = qsp = inRep = inWould = qInTt = qInAny = 0;
    }

    /** Index of the key, inserting it. A full map (never reached at the budgets used) shares slot 0 and is counted. */
    private static int slot(long key) {
        long k = key == 0 ? 1 : key;
        int i = (int) ((k * 0x9E3779B97F4A7C15L) >>> (64 - BITS));
        while (true) {
            if (keys[i] == k) {
                return i;
            }
            if (keys[i] == 0) {
                if (used > CAP - CAP / 8) {
                    dropped++;
                    return 0;
                }
                used++;
                keys[i] = k;
                visD[i] = visK[i] = stD[i] = loD[i] = upD[i] = seen[i] = pvIt[i] = 0;
                qLo[i] = Integer.MIN_VALUE;
                qUp[i] = Integer.MAX_VALUE;
                return i;
            }
            i = (i + 1) & (CAP - 1);
        }
    }

    static void enterAb(long key, int alpha, int beta) {
        calls++;
        abEntries++;
        if (!STATS) {
            return;
        }
        int s = ++sp;
        fSlot[s] = slot(key);
        fD[s] = 0;
        fA[s] = alpha;
        fB[s] = beta;
        fFlag[s] = 0;
        fExit[s] = OTHER;
        fTtMove[s] = -1;
        fBest[s] = -1;
        fCutIdx[s] = 0;
        fCalls[s] = calls;
    }

    /** After the table probe of a node that is past the draw and horizon returns. */
    static void probe(int depth, long ttData, boolean usable, boolean hasTtScore, boolean cut) {
        int s = sp, i = fSlot[s], alpha = fA[s], beta = fB[s];
        int d = Math.min(depth, 127);
        boolean hit = ttData != TranspositionTable.MISS;
        int ttDepth = hit ? TranspositionTable.depthOf(ttData) : -1;
        boolean would = false;
        int cat;
        fD[s] = d;
        if (hit) {
            fFlag[s] |= 8;
        }
        fBound[s] = hit ? TranspositionTable.boundOf(ttData).ordinal() : 3;
        if (cut) {
            cat = 0;
            fExit[s] = TTCUT;
        } else if (visD[i] >= d) {
            would = (loD[i] >= d && Math.abs(loS[i]) < MATE && loS[i] >= beta)
                    || (upD[i] >= d && Math.abs(upS[i]) < MATE && upS[i] <= alpha);
            if (hit && ttDepth >= d) {
                if (!usable) {
                    cat = 9;
                } else if (Math.abs(TranspositionTable.scoreOf(ttData)) >= MATE) {
                    cat = 8;
                } else if (hasTtScore) {
                    cat = 7;
                } else {
                    cat = 6;
                }
            } else if (stD[i] >= d) {
                cat = hit ? 11 : 10;
            } else {
                cat = switch (visK[i]) {
                    case RFP -> 12;
                    case RAZOR -> 13;
                    case NMP -> 14;
                    default -> 15;
                };
            }
            if (inRep == 0) {
                inRep = 1;
                fFlag[s] |= 1;
            }
            if (would && inWould == 0) {
                inWould = 1;
                fFlag[s] |= 2;
            }
        } else if (hit) {
            cat = d - ttDepth == 1 ? 3 : d - ttDepth == 2 ? 4 : 5;
        } else {
            cat = visD[i] > 0 ? 2 : 1;
        }
        fCat[s] = cat;
        main[cat][would ? 1 : 0][Math.min(d, DB - 1)]++;
    }

    static void eval(long key) {
        evals++;
        if (!STATS) {
            return;
        }
        int i = slot(key);
        if ((seen[i] & 1) != 0) {
            evalRepeat++;
        }
        seen[i] |= 1;
    }

    /** The static value of a main search node, and whether the table held an entry for it. */
    static void mainEval() {
        if (!STATS) {
            return;
        }
        mainEvals++;
        if ((fFlag[sp] & 8) != 0) {
            mainEvalTtHit++;
        }
    }

    /** A store with an upper bound: whether the slot's old move is replaced by the fail low's move. */
    static void upperStore(int oldMove, int newMove) {
        upperStores++;
        if (oldMove != coeusyk.game.chess.core.models.Move.NONE) {
            upperHadMove++;
            if (oldMove != newMove) {
                upperChangedMove++;
            }
        }
    }

    static void loop(int ttMove) {
        fFlag[sp] |= 4;
        fTtMove[sp] = ttMove;
    }

    static void cutoff(int moveIndex) {
        fCutIdx[sp] = moveIndex;
    }

    static void ret(int kind) {
        fExit[sp] = kind;
    }

    static void best(int move) {
        fBest[sp] = move;
    }

    static void exitAb(int r, boolean aborted) {
        if (!STATS) {
            return;
        }
        int s = sp--;
        int i = fSlot[s], d = fD[s], flag = fFlag[s];
        long sub = calls - fCalls[s];
        if ((flag & 1) != 0) {
            inRep = 0;
            repSub[fCat[s]] += sub;
        }
        if ((flag & 2) != 0) {
            inWould = 0;
            wouldSub[fCat[s]] += sub;
        }
        if (aborted || d == 0 || fExit[s] == TTCUT) {
            return;
        }
        int alpha = fA[s], beta = fB[s];
        boolean pv = beta - alpha > 1;
        if (d >= visD[i]) {
            visD[i] = (byte) d;
            visK[i] = (byte) fExit[s];
        }
        if (fExit[s] == STORED && d > stD[i]) {
            stD[i] = (byte) d;
        }
        if (r > alpha && (d > loD[i] || (d == loD[i] && r > loS[i]))) {
            loD[i] = (byte) d;
            loS[i] = r;
        }
        if (r < beta && (d > upD[i] || (d == upD[i] && r < upS[i]))) {
            upD[i] = (byte) d;
            upS[i] = r;
        }
        if ((flag & 4) != 0) {
            int kind = pv ? 0 : r >= beta ? 1 : 2;
            int db = Math.min(d, DB - 1);
            int has = fTtMove[s] != coeusyk.game.chess.core.models.Move.NONE ? 1 : 0;
            tmN[kind][db][has]++;
            tmCalls[kind][db][has] += sub + 1;
            tmLog[kind][db][has] += Math.log(sub + 1);
            if (fCutIdx[s] == 1) {
                tmFirst[kind][db][has]++;
            }
            int code = has == 1 ? fBound[s] : 3;
            if (!pv) {
                tmb[code][db][0]++;
                tmb[code][db][1] += r >= beta ? 1 : 0;
                tmb[code][db][2] += fCutIdx[s] == 1 ? 1 : 0;
                tmb[code][db][3] += sub + 1;
            } else if (r > alpha && r < beta && has == 1 && fBest[s] > -1) {
                pvb[code][0]++;
                pvb[code][1] += fTtMove[s] == fBest[s] ? 1 : 0;
            }
            // a fail low's best move is only the highest upper bound, so the stability figures leave it out
            if (pv && r > alpha && fBest[s] != -1 && fBest[s] != coeusyk.game.chess.core.models.Move.NONE) {
                if (has == 0) {
                    pvNoTt++;
                } else if (fTtMove[s] == fBest[s]) {
                    pvTtBest++;
                } else {
                    pvTtOther++;
                }
                if (pvIt[i] != 0 && pvIt[i] < iteration) {
                    if (pvMove[i] == fBest[s]) {
                        pvSame++;
                    } else {
                        pvDiff++;
                    }
                }
                pvIt[i] = (byte) iteration;
                pvMove[i] = fBest[s];
            }
        }
    }

    /** At quiescence entry. The table is only read. */
    static void enterQ(long key, long ttData, int halfmoveClock, int alpha, int beta, int qPly) {
        calls++;
        qEntries++;
        if (!STATS) {
            return;
        }
        int i = slot(key);
        int s = ++qsp;
        gSlot[s] = i;
        gA[s] = alpha;
        gB[s] = beta;
        gFlag[s] = 0;
        gCalls[s] = calls;
        boolean pv = beta - alpha > 1;
        boolean hit = ttData != TranspositionTable.MISS;
        boolean ttWould = false;
        if (hit && !Searcher.fiftyMoveSensitive(halfmoveClock, TranspositionTable.depthOf(ttData))
                && Math.abs(TranspositionTable.scoreOf(ttData)) < MATE) {
            int sc = TranspositionTable.scoreOf(ttData);
            TTBound b = TranspositionTable.boundOf(ttData);
            ttWould = switch (b) {
                case EXACT -> !(pv && sc > alpha && sc < beta);
                case LOWER_BOUND -> sc >= beta;
                case UPPER_BOUND -> sc <= alpha;
            };
        }
        boolean mainWould = visD[i] >= 1
                && ((loD[i] >= 1 && Math.abs(loS[i]) < MATE && loS[i] >= beta)
                || (upD[i] >= 1 && Math.abs(upS[i]) < MATE && upS[i] <= alpha));
        boolean qWould = (qLo[i] != Integer.MIN_VALUE && Math.abs(qLo[i]) < MATE && qLo[i] >= beta)
                || (qUp[i] != Integer.MAX_VALUE && Math.abs(qUp[i]) < MATE && qUp[i] <= alpha);
        boolean seenQ = (seen[i] & 2) != 0;
        q[0]++;
        if (qPly == 0) q[1]++;
        if (hit) q[2]++;
        if (ttWould) q[3]++;
        if (mainWould) q[4]++;
        if (qWould) q[5]++;
        if (mainWould || qWould) q[6]++;
        if (seenQ) q[7]++;
        if (visD[i] >= 1) q[8]++;
        if (seenQ || visD[i] >= 1) q[9]++;
        if (qPly == 0 && ttWould) q[10]++;
        if (qWould && !mainWould) q[11]++;
        if (ttWould && inWould != 0) q[12]++;
        if (ttWould && qInTt == 0) {
            qInTt = 1;
            gFlag[s] |= 1;
        }
        if ((mainWould || qWould) && qInAny == 0) {
            qInAny = 1;
            gFlag[s] |= 2;
        }
        seen[i] |= 2;
    }

    static void exitQ(int r, boolean aborted) {
        if (!STATS) {
            return;
        }
        int s = qsp--;
        long sub = calls - gCalls[s];
        if ((gFlag[s] & 1) != 0) {
            qInTt = 0;
            qTtSub += sub;
        }
        if ((gFlag[s] & 2) != 0) {
            qInAny = 0;
            qAnySub += sub;
        }
        if (aborted) {
            return;
        }
        int i = gSlot[s];
        if (r > gA[s]) {
            qLo[i] = Math.max(qLo[i], r);
        }
        if (r < gB[s]) {
            qUp[i] = Math.min(qUp[i], r);
        }
    }

    static void depthDone(int depth) {
        depthCalls.append(depthCalls.length() == 0 ? "" : ",").append('[').append(depth).append(',').append(calls).append(']');
        iteration = Math.min(120, depth + 1);
    }

    /** result: 0 inside the window, 1 fail low, 2 fail high, 3 the full window pass after two failures. */
    static void aspPass(int depth, int result, long passCalls) {
        asp.append(asp.length() == 0 ? "" : ",").append('[').append(depth).append(',').append(result).append(',')
                .append(passCalls).append(']');
    }

    static void dump(int depthReached) {
        StringBuilder b = new StringBuilder("info string lab {");
        b.append("\"depth\":").append(depthReached).append(",\"calls\":").append(calls)
                .append(",\"ab\":").append(abEntries).append(",\"qs\":").append(qEntries)
                .append(",\"evals\":").append(evals).append(",\"depthCalls\":[").append(depthCalls)
                .append("],\"asp\":[").append(asp).append(']');
        if (STATS) {
            b.append(",\"evalRepeat\":").append(evalRepeat).append(",\"mainEvals\":").append(mainEvals)
                    .append(",\"mainEvalTtHit\":").append(mainEvalTtHit).append(",\"dropped\":").append(dropped)
                    .append(",\"main\":{");
            for (int c = 0; c < CAT.length; c++) {
                b.append(c == 0 ? "" : ",").append('"').append(CAT[c]).append("\":{\"n\":")
                        .append(Arrays.toString(main[c][0])).append(",\"would\":").append(Arrays.toString(main[c][1]))
                        .append(",\"repSub\":").append(repSub[c]).append(",\"wouldSub\":").append(wouldSub[c]).append('}');
            }
            b.append("},\"tm\":").append(Arrays.deepToString(tmN)).append(",\"tmCalls\":").append(Arrays.deepToString(tmCalls))
                    .append(",\"tmFirst\":").append(Arrays.deepToString(tmFirst))
                    .append(",\"tmLog\":").append(Arrays.deepToString(tmLog))
                    .append(",\"pv\":[").append(pvSame).append(',').append(pvDiff).append(',').append(pvTtBest)
                    .append(',').append(pvTtOther).append(',').append(pvNoTt).append(']')
                    .append(",\"q\":").append(Arrays.toString(q)).append(",\"qTtSub\":").append(qTtSub)
                    .append(",\"qAnySub\":").append(qAnySub)
                    .append(",\"tmb\":").append(Arrays.deepToString(tmb)).append(",\"pvb\":").append(Arrays.deepToString(pvb))
                    .append(",\"upper\":[").append(upperStores).append(',').append(upperHadMove).append(',')
                    .append(upperChangedMove).append(']');
        }
        System.out.println(b.append('}'));
        System.out.flush();
    }
}
