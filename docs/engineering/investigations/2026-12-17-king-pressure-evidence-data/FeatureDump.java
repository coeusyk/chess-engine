import coeusyk.game.chess.core.bitboard.AttackTables;
import coeusyk.game.chess.core.eval.Attacks;
import coeusyk.game.chess.core.models.*;
import java.nio.file.*;
import java.util.*;

/** Feature differences (white minus black) for the families fixed in RULES.md. Squares use a8 = 0, "own" moves up. */
public class FeatureDump {
    static final long A = 0x0101010101010101L, NA = ~A, NH = ~(A << 7);
    static final int[] TABLE = {0,0,1,2,3,5,7,9,12,15,18,22,26,30,35,40,45,50,56,62,68,75,82,89,97,105,113,122,131,140,150,160};
    static final long LIGHT = lightSquares();
    static final List<String> NAMES = new ArrayList<>();
    static boolean naming = true;

    static long lightSquares() { long m = 0; for (int s = 0; s < 64; s++) if (((s / 8 + s % 8) & 1) == 0) m |= 1L << s; return m; }
    static int n(long b) { return Long.bitCount(b); }
    static long flip(long b) { return Long.reverseBytes(b); }
    static long fileOf(int f) { return f < 0 || f > 7 ? 0 : A << f; }
    static long near(int f) { return fileOf(f - 1) | fileOf(f) | fileOf(f + 1); }
    static long ahead(int s) { int r = s / 8; return r == 0 ? 0 : (1L << (r * 8)) - 1; }
    static int dist(int a, int b) { return Math.max(Math.abs(a / 8 - b / 8), Math.abs(a % 8 - b % 8)); }

    static int put(int[] f, int i, String name, int v) { if (naming) NAMES.add(name); f[i] = v; return i + 1; }

    /** o and e: pawns, knights, bishops, rooks, queens, king. Own pawns move towards row 0. */
    static int[] side(long[] o, long[] e, boolean ownToMove) {
        int[] f = new int[90];
        long own = o[0]|o[1]|o[2]|o[3]|o[4]|o[5], opp = e[0]|e[1]|e[2]|e[3]|e[4]|e[5], occ = own | opp;
        long oPawnAtk = Attacks.whitePawnAttacks(o[0]), ePawnAtk = Attacks.blackPawnAttacks(e[0]);
        int ok = Long.numberOfTrailingZeros(o[5]), ek = Long.numberOfTrailingZeros(e[5]);
        long okRing = AttackTables.KING_ATTACKS[ok], ekRing = AttackTables.KING_ATTACKS[ek];
        long zone = ekRing | e[5];
        if (ek / 8 + 2 < 8) zone |= near(ek % 8) & (0xFFL << ((ek / 8 + 2) * 8));
        long[] oa = new long[5], ea = new long[5];
        oa[0] = oPawnAtk; ea[0] = ePawnAtk;
        long twice = 0, all = oPawnAtk | okRing, eAll = ePawnAtk | ekRing, eNoKing = ePawnAtk;
        twice = oPawnAtk & okRing;
        int[] mob = new int[5], low = new int[5];
        int weight = 0, attackers = 0, zoneHits = 0, queenZone = 0;
        int[] lim = {0, 1, 2, 3, 5}, w = {0, 6, 2, 12, 0};
        for (int p = 1; p <= 4; p++) {
            for (long b = o[p]; b != 0; b &= b - 1) {
                int s = Long.numberOfTrailingZeros(b);
                long at = att(p, s, occ);
                oa[p] |= at; twice |= all & at; all |= at;
                int m = n(at & ~own & ~ePawnAtk);
                mob[p] += m; if (m <= lim[p]) low[p]++;
                if ((at & zone) != 0) { weight += w[p]; attackers++; zoneHits += n(at & ekRing); if (p == 4) queenZone = 1; }
            }
            for (long b = e[p]; b != 0; b &= b - 1) { long at = att(p, Long.numberOfTrailingZeros(b), occ); ea[p] |= at; eAll |= at; eNoKing |= at; }
        }
        int i = 0;
        // R: existing terms
        String[] pn = {"P", "N", "B", "R", "Q"};
        for (int p = 0; p < 5; p++) i = put(f, i, "R.mat" + pn[p], n(o[p]));
        for (int p = 1; p < 5; p++) i = put(f, i, "R.mob" + pn[p], mob[p]);
        boolean castled = ok == 62 || ok == 63 || ok == 58 || ok == 57;
        int row = ok / 8;
        i = put(f, i, "R.shield2", castled ? n(o[0] & near(ok % 8) & (0xFFL << ((row - 1) * 8))) : 0);
        i = put(f, i, "R.shield3", castled ? n(o[0] & near(ok % 8) & (0xFFL << ((row - 2) * 8))) : 0);
        int open = 0, half = 0;
        for (int c = ok % 8 - 1; c <= ok % 8 + 1; c++) { long m = fileOf(c); if (m != 0 && (o[0] & m) == 0) { if ((e[0] & m) == 0) open++; else half++; } }
        i = put(f, i, "R.kopen", open); i = put(f, i, "R.khalf", half);
        i = put(f, i, "R.safety", TABLE[Math.min(31, weight)]);
        i = put(f, i, "R.bpair", n(o[2]) >= 2 ? 1 : 0);
        i = put(f, i, "R.rook7", n(o[3] & 0xFF00L));
        int ro = 0, rs = 0;
        for (long b = o[3]; b != 0; b &= b - 1) { long m = fileOf(Long.numberOfTrailingZeros(b) % 8); if ((o[0] & m) == 0) { if ((e[0] & m) == 0) ro++; else rs++; } }
        i = put(f, i, "R.ropen", ro); i = put(f, i, "R.rsemi", rs);
        i = put(f, i, "R.outpost", n(o[1] & 0x000000FFFFFF0000L & ~ePawnAtk));
        long nb = ((o[0] & NA) >>> 1) | ((o[0] & NH) << 1);
        long diag = oPawnAtk | (((o[0] & NA) << 7) | ((o[0] & NH) << 9));
        i = put(f, i, "R.conn", n(o[0] & (nb | diag)));
        int iso = 0, dbl = 0, isoHalf = 0, back = 0, backHalf = 0, phal = 0, supp = 0;
        int[] pas = new int[8];
        int blocked = 0, rbehind = 0, free = 0, safeStop = 0, eKing = 0, oKing = 0, backed = 0, unstop = 0;
        for (long b = o[0]; b != 0; b &= b - 1) {
            int s = Long.numberOfTrailingZeros(b), c = s % 8, r = s / 8, adv = 7 - r; // adv: rank index, 1 at home, 6 one step away
            long adj = fileOf(c - 1) | fileOf(c + 1), up = ahead(s);
            boolean halfOpen = (e[0] & fileOf(c)) == 0;
            if ((o[0] & adj) == 0) { iso++; if (halfOpen) isoHalf++; }
            else if ((o[0] & adj & ~up) == 0 && (ePawnAtk & (1L << (s - 8))) != 0) { back++; if (halfOpen) backHalf++; }
            if ((o[0] & fileOf(c) & up) != 0) dbl++;
            if ((nb & (1L << s)) != 0) phal += adv; if ((oPawnAtk & (1L << s)) != 0) supp += adv;
            if ((e[0] & near(c) & up) == 0) {
                pas[adv]++;
                int stop = s - 8, k = Math.max(0, adv - 2);
                long path = fileOf(c) & up;
                if ((opp & (1L << stop)) != 0) blocked += k;
                if ((o[3] & fileOf(c) & ~up) != 0) rbehind++;
                if (((opp | eAll) & path) == 0) free += k;
                if (((opp | eAll) & (1L << stop)) == 0) safeStop += k;
                eKing += k * dist(ek, stop); oKing += k * dist(ok, stop);
                if (((oPawnAtk | nb) & (1L << s)) != 0) backed += k;
                if ((e[1]|e[2]|e[3]|e[4]) == 0 && (own & path) == 0 && dist(ek, c) - (ownToMove ? 0 : 1) > Math.min(5, r)) unstop = 1;
            }
        }
        i = put(f, i, "R.iso", iso); i = put(f, i, "R.dbl", dbl);
        i = put(f, i, "R.pas23", pas[1] + pas[2]);
        for (int r = 3; r <= 6; r++) i = put(f, i, "R.pas" + (r + 1), pas[r]);
        i = put(f, i, "R.blocked", blocked); i = put(f, i, "R.rbehind", rbehind);
        long pieces = own & ~o[5];
        i = put(f, i, "R.hang", n(pieces & eAll & ~all));
        i = put(f, i, "R.kcentre", Math.min(ok % 8, 7 - ok % 8) + Math.min(ok / 8, 7 - ok / 8));
        // K: king danger, own side attacking
        long safe = ~own & ~eAll;
        long bc = Attacks.bishopAttacks(ek, occ), rc = Attacks.rookAttacks(ek, occ);
        int sn = n(AttackTables.KNIGHT_ATTACKS[ek] & oa[1] & safe), sb = n(bc & oa[2] & safe), sr = n(rc & oa[3] & safe), sq = n((bc | rc) & oa[4] & safe);
        i = put(f, i, "K.checkN", Math.min(1, sn)); i = put(f, i, "K.checkB", Math.min(1, sb));
        i = put(f, i, "K.checkR", Math.min(1, sr)); i = put(f, i, "K.checkQ", Math.min(1, sq));
        i = put(f, i, "K.queenZone", queenZone);
        i = put(f, i, "K.multi", Math.max(0, attackers - 1) * (o[4] != 0 ? 1 : 0));
        i = put(f, i, "K.ringHits", zoneHits);
        i = put(f, i, "K.weakRing", n(ekRing & all & ~eNoKing));
        i = put(f, i, "K.weakRing2", n(ekRing & twice & ~eNoKing));
        i = put(f, i, "K.storm", o[4] != 0 ? n(o[0] & near(ek % 8) & 0x000000FFFFFFFF00L) : 0);
        // T: threats
        i = put(f, i, "T.pMinor", n(oPawnAtk & (e[1] | e[2]))); i = put(f, i, "T.pRook", n(oPawnAtk & e[3])); i = put(f, i, "T.pQueen", n(oPawnAtk & e[4]));
        i = put(f, i, "T.mRook", n((oa[1] | oa[2]) & e[3])); i = put(f, i, "T.mQueen", n((oa[1] | oa[2]) & e[4])); i = put(f, i, "T.rQueen", n(oa[3] & e[4]));
        long push = (o[0] >>> 8) & ~occ; push |= ((push & (0xFFL << 40)) >>> 8) & ~occ; push &= ~ePawnAtk & (all | ~eAll);
        i = put(f, i, "T.push", n(Attacks.whitePawnAttacks(push) & (e[1]|e[2]|e[3]|e[4]) & ~oPawnAtk));
        i = put(f, i, "T.looseMinor", n((e[1] | e[2]) & all & ~eAll)); i = put(f, i, "T.looseMajor", n((e[3] | e[4]) & all & ~eAll));
        i = put(f, i, "T.loosePawn", n(e[0] & all & ~eAll));
        // P: passers
        i = put(f, i, "P.free", free); i = put(f, i, "P.safeStop", safeStop); i = put(f, i, "P.eKing", eKing); i = put(f, i, "P.oKing", oKing);
        i = put(f, i, "P.backed", backed); i = put(f, i, "P.unstop", unstop);
        // M: piece quality
        for (int p = 1; p < 5; p++) i = put(f, i, "M.low" + pn[p], low[p]);
        int on = 0, ob = 0, bad = 0, badBlocked = 0;
        for (long b = (o[1] | o[2]) & 0x000000FFFFFF0000L & oPawnAtk; b != 0; b &= b - 1) {
            int s = Long.numberOfTrailingZeros(b), c = s % 8;
            if ((e[0] & (fileOf(c - 1) | fileOf(c + 1)) & ahead(s)) == 0) { if ((o[1] & (1L << s)) != 0) on++; else ob++; }
        }
        long stuck = o[0] & (occ << 8) & (fileOf(2) | fileOf(3) | fileOf(4) | fileOf(5));
        for (long b = o[2]; b != 0; b &= b - 1) { long col = (b & -b & LIGHT) != 0 ? LIGHT : ~LIGHT; bad += n(o[0] & col); badBlocked += n(o[0] & col) * n(stuck); }
        i = put(f, i, "M.outN", on); i = put(f, i, "M.outB", ob); i = put(f, i, "M.badB", bad); i = put(f, i, "M.badBlocked", badBlocked);
        // S: pawn structure
        i = put(f, i, "S.back", back); i = put(f, i, "S.backHalf", backHalf); i = put(f, i, "S.isoHalf", isoHalf); i = put(f, i, "S.phalanx", phal); i = put(f, i, "S.supported", supp);
        naming = false;
        return Arrays.copyOf(f, i);
    }

    static long att(int p, int s, long occ) {
        return p == 1 ? AttackTables.KNIGHT_ATTACKS[s] : p == 2 ? Attacks.bishopAttacks(s, occ) : p == 3 ? Attacks.rookAttacks(s, occ) : Attacks.queenAttacks(s, occ);
    }

    static int[] diff(Board b) {
        long[] w = {b.getWhitePawns(), b.getWhiteKnights(), b.getWhiteBishops(), b.getWhiteRooks(), b.getWhiteQueens(), b.getWhiteKing()};
        long[] k = {b.getBlackPawns(), b.getBlackKnights(), b.getBlackBishops(), b.getBlackRooks(), b.getBlackQueens(), b.getBlackKing()};
        long[] wf = new long[6], kf = new long[6];
        for (int i = 0; i < 6; i++) { wf[i] = flip(w[i]); kf[i] = flip(k[i]); }
        boolean white = Piece.isWhite(b.getActiveColor());
        int[] x = side(w, k, white), y = side(kf, wf, !white);
        for (int i = 0; i < x.length; i++) x[i] -= y[i];
        return x;
    }

    static String mirror(String fen) {
        String[] p = fen.split(" ");
        String[] r = p[0].split("/");
        StringBuilder s = new StringBuilder();
        for (int i = 7; i >= 0; i--) for (char c : ((i < 7 ? "/" : "") + r[i]).toCharArray()) s.append(Character.isUpperCase(c) ? Character.toLowerCase(c) : Character.toUpperCase(c));
        return s + (p[1].equals("w") ? " b" : " w") + " - - 0 1";
    }

    public static void main(String[] a) throws Exception {
        StringBuilder out = new StringBuilder();
        List<String> fens = Files.readAllLines(Path.of(a[0]));
        for (int j = 0; j < fens.size(); j++) {
            Board b = new Board(fens.get(j));
            int[] d = diff(b);
            if (j < 3000) { // self-check: swapping the colours must negate every feature
                int[] m = diff(new Board(mirror(fens.get(j))));
                for (int i = 0; i < d.length; i++) if (d[i] != -m[i]) throw new AssertionError(NAMES.get(i) + " " + fens.get(j));
            }
            int phase = Math.min(24, n(b.getWhiteKnights() | b.getBlackKnights() | b.getWhiteBishops() | b.getBlackBishops())
                + 2 * n(b.getWhiteRooks() | b.getBlackRooks()) + 4 * n(b.getWhiteQueens() | b.getBlackQueens()));
            if (j == 0) out.append("phase\t").append(String.join("\t", NAMES)).append('\n');
            out.append(phase);
            for (int v : d) out.append('\t').append(v);
            out.append('\n');
        }
        Files.writeString(Path.of(a[1]), out);
    }
}
