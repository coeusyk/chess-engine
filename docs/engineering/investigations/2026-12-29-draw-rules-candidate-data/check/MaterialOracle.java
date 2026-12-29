import coeusyk.game.chess.core.models.Board;

import java.util.HashMap;
import java.util.Map;
import java.util.Random;

/**
 * Independent reference for "can any checkmate exist with this material". No engine code is used for the truth:
 * own attack and mate test, exhaustive over placements, closed under captures. The engine's answer is then
 * compared with it on random placements. Square 0 is a1 here.
 * Types: 0 white knight, 1 black knight, 2 white light bishop, 3 white dark bishop, 4 black light, 5 black dark.
 */
public class MaterialOracle {
    static final boolean[] WHITE = {true, false, true, true, false, false};
    static final boolean[] KNIGHT = {true, true, false, false, false, false};
    static final int[] SQCOL = {-1, -1, 1, 0, 1, 0};
    static final char[] CH = {'N', 'n', 'B', 'B', 'b', 'b'};
    static final Map<String, Boolean> DEAD = new HashMap<>();

    static int colour(int s) { return ((s % 8) + (s / 8)) % 2; } // 0 dark, 1 light

    static boolean adjacent(int a, int b) {
        return Math.abs(a % 8 - b % 8) <= 1 && Math.abs(a / 8 - b / 8) <= 1;
    }

    // position scratch
    static final int[] type = new int[8];
    static final int[] sq = new int[8];
    static int n;

    static boolean pieceAttacks(int i, int target, long occ) {
        int s = sq[i];
        int df = target % 8 - s % 8, dr = target / 8 - s / 8;
        if (KNIGHT[type[i]]) return Math.abs(df * dr) == 2;
        if (df == 0 || Math.abs(df) != Math.abs(dr)) return false;
        int step = Integer.signum(dr) * 8 + Integer.signum(df);
        for (int t = s + step; t != target; t += step) if ((occ & (1L << t)) != 0) return false;
        return true;
    }

    static boolean attackedBy(boolean white, int target, long occ, int enemyKing, int skip) {
        if (enemyKing != target && adjacent(enemyKing, target)) return true;
        for (int i = 0; i < n; i++) {
            if (i != skip && WHITE[type[i]] == white && pieceAttacks(i, target, occ)) return true;
        }
        return false;
    }

    static boolean mated(boolean white, int k, int ek) {
        long occ = (1L << k) | (1L << ek);
        for (int i = 0; i < n; i++) occ |= 1L << sq[i];
        int checkers = 0, checker = -1;
        for (int i = 0; i < n; i++) {
            if (WHITE[type[i]] != white && pieceAttacks(i, k, occ)) { checkers++; checker = i; }
        }
        if (checkers == 0) return false;
        for (int df = -1; df <= 1; df++) for (int dr = -1; dr <= 1; dr++) {
            int f = k % 8 + df, r = k / 8 + dr;
            if ((df == 0 && dr == 0) || f < 0 || f > 7 || r < 0 || r > 7) continue;
            int t = r * 8 + f;
            if (t == ek) continue;
            int victim = -1;
            boolean own = false;
            for (int i = 0; i < n; i++) if (sq[i] == t) { if (WHITE[type[i]] == white) own = true; else victim = i; }
            if (own) continue;
            if (!attackedBy(!white, t, occ & ~(1L << k), ek, victim)) return false;
        }
        if (checkers > 1) return true;
        // capture the checker or block the line
        long targets = 1L << sq[checker];
        if (!KNIGHT[type[checker]]) {
            int s = sq[checker];
            int step = Integer.signum(k / 8 - s / 8) * 8 + Integer.signum(k % 8 - s % 8);
            for (int t = s + step; t != k; t += step) targets |= 1L << t;
        }
        for (int i = 0; i < n; i++) {
            if (WHITE[type[i]] != white) continue;
            for (long m = targets; m != 0; m &= m - 1) {
                int t = Long.numberOfTrailingZeros(m);
                if (!pieceAttacks(i, t, occ)) continue;
                int from = sq[i];
                int victim = t == sq[checker] ? checker : -1;
                long after = (occ & ~(1L << from)) | (1L << t);
                sq[i] = t;
                boolean exposed = attackedBy(!white, k, after, ek, victim);
                sq[i] = from;
                if (!exposed) return false;
            }
        }
        return true;
    }

    static boolean place(int idx, long occ, boolean white, int k, int ek) {
        if (idx == n) return mated(white, k, ek);
        int start = idx > 0 && type[idx - 1] == type[idx] ? sq[idx - 1] + 1 : 0;
        for (int s = start; s < 64; s++) {
            if ((occ & (1L << s)) != 0) continue;
            if (SQCOL[type[idx]] >= 0 && colour(s) != SQCOL[type[idx]]) continue;
            sq[idx] = s;
            if (place(idx + 1, occ | (1L << s), white, k, ek)) return true;
        }
        return false;
    }

    static boolean mateExists(int[] c) {
        n = 0;
        for (int t = 0; t < 6; t++) for (int j = 0; j < c[t]; j++) type[n++] = t;
        boolean oneColourBishops = c[0] + c[1] == 0 && (c[2] + c[4] == 0 || c[3] + c[5] == 0);
        int bishopColour = c[2] + c[4] > 0 ? 1 : 0;
        for (int side = 0; side < 2; side++) {
            boolean white = side == 0;
            for (int k = 0; k < 64; k++) {
                if (oneColourBishops && n > 0 && colour(k) != bishopColour) continue; // no check is possible
                for (int ek = 0; ek < 64; ek++) {
                    if (ek == k || adjacent(k, ek)) continue;
                    if (place(0, (1L << k) | (1L << ek), white, k, ek)) return true;
                }
            }
        }
        return false;
    }

    static boolean dead(int[] c) {
        String key = java.util.Arrays.toString(c);
        Boolean known = DEAD.get(key);
        if (known != null) return known;
        boolean d = !mateExists(c);
        for (int t = 0; t < 6 && d; t++) {
            if (c[t] == 0) continue;
            int[] sub = c.clone();
            sub[t]--;
            d = dead(sub);
        }
        DEAD.put(key, d);
        return d;
    }

    public static void main(String[] args) {
        int maxExhaustive = Integer.parseInt(args[0]);
        long samples = Long.parseLong(args[1]);
        long t0 = System.nanoTime();
        int classes = 0, deadClasses = 0;
        int[] c = new int[6];
        for (int total = 0; total <= maxExhaustive; total++) {
            for (int code = 0; code < Math.pow(total + 1, 6); code++) {
                int x = code, sum = 0;
                for (int t = 0; t < 6; t++) { c[t] = x % (total + 1); x /= total + 1; sum += c[t]; }
                if (sum != total) continue;
                classes++;
                if (dead(c)) deadClasses++;
            }
            System.out.println("classes up to " + total + " minors done: " + classes + ", dead " + deadClasses
                    + ", " + (System.nanoTime() - t0) / 1_000_000_000L + " s");
        }

        Random r = new Random(20261229L);
        long agree = 0, engineDeadButMateExists = 0, deadButEngineSaysNo = 0, deadSamples = 0, beyond = 0;
        int shown = 0;
        long[] byMinors = new long[9];
        for (long s = 0; s < samples; s++) {
            int minors = r.nextInt(8);
            boolean oneColour = r.nextInt(10) < 5;
            int col = r.nextInt(2);
            int[] cnt = new int[6];
            char[] board = new char[64];
            int wk, bk;
            do { wk = r.nextInt(64); bk = r.nextInt(64); } while (wk == bk || adjacent(wk, bk));
            board[wk] = 'K';
            board[bk] = 'k';
            int placed = 0;
            while (placed < minors) {
                int s2 = r.nextInt(64);
                if (board[s2] != 0) continue;
                boolean knight = !oneColour && r.nextInt(3) == 0;
                boolean white = r.nextBoolean();
                if (oneColour && colour(s2) != col) continue;
                int t = knight ? (white ? 0 : 1) : (white ? (colour(s2) == 1 ? 2 : 3) : (colour(s2) == 1 ? 4 : 5));
                cnt[t]++;
                board[s2] = CH[t];
                placed++;
            }
            StringBuilder fen = new StringBuilder();
            for (int rank = 7; rank >= 0; rank--) {
                int gap = 0;
                for (int file = 0; file < 8; file++) {
                    char p = board[rank * 8 + file];
                    if (p == 0) { gap++; continue; }
                    if (gap > 0) { fen.append(gap); gap = 0; }
                    fen.append(p);
                }
                if (gap > 0) fen.append(gap);
                if (rank > 0) fen.append('/');
            }
            fen.append(r.nextBoolean() ? " w - - 0 1" : " b - - 0 1");
            boolean truth;
            if (minors <= maxExhaustive) {
                truth = dead(cnt);
            } else {
                // by argument, not enumeration: one-colour bishops can never mate, anything else still can
                truth = cnt[0] + cnt[1] == 0 && (cnt[2] + cnt[4] == 0 || cnt[3] + cnt[5] == 0);
                beyond++;
            }
            boolean engine = new Board(fen.toString()).isInsufficientMaterial();
            if (truth) deadSamples++;
            byMinors[minors]++;
            if (engine == truth) agree++;
            else {
                if (engine) engineDeadButMateExists++; else deadButEngineSaysNo++;
                if (shown++ < 8) System.out.println("DIFF engine=" + engine + " reference=" + truth + " " + fen);
            }
        }
        System.out.println("samples " + samples + " agree " + agree + " dead-by-reference " + deadSamples
                + " engineDeadButMateExists " + engineDeadButMateExists + " deadButEngineSaysNo " + deadButEngineSaysNo
                + " samplesBeyondEnumeration " + beyond);
        System.out.println("by number of minors " + java.util.Arrays.toString(byMinors));
        System.out.println("total " + (System.nanoTime() - t0) / 1_000_000_000L + " s");
    }
}
