import coeusyk.game.chess.core.eval.Kpk;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

/**
 * Why does exact KPK knowledge conflict with Empyrean I's scores? Offline, against an engine jar whose NNUE evaluator
 * returns the network's own score (develop at bfc08c9b, no KPK on the network path).
 *
 * 1. Every legal king, white pawn and king position, both sides to move: the network's score from White's view,
 *    grouped by the table's verdict and the pawn's rank. Black pawns are the colour mirror, and the evaluator is colour
 *    symmetric (NnueColorFlipSymmetryTest), so they add nothing.
 * 2. Every legal king, white queen and king position in which the queen cannot simply be taken and the side to move
 *    has a legal move: the network's score from White's view (the queen endings a won KPK leads to).
 * 3. The promotions KpkScale checks (pawn on the seventh, White to move, queening square free, the new queen not
 *    simply taken, no mate or stalemate at once): the network's score after the promotion.
 * 4. Candidate scores for exact wins, judged by the static parts of the registered KPK check: won above 0, the
 *    local inversions (score before the promotion above the network's score after it), Classical's KpkTest bounds
 *    (every won ending below every queen ending; every step of the pawn to the sixth or seventh rank raises the
 *    score), and the distance from the mate and tablebase ranges. Draws are 0 in every candidate.
 *
 * Usage: java -cp ENGINE.jar KpkConflict.java NETWORK.nnue
 */
public class KpkConflict {
    static NnueEvaluator eval;

    public static void main(String[] args) throws Exception {
        Locale.setDefault(Locale.ROOT);
        eval = new NnueEvaluator(NnueNetwork.load(Path.of(args[0])));

        // ---- 1. KPK ------------------------------------------------------------------------------------------
        // net[side][p][wk][bk], side 0 = White to move; Integer.MIN_VALUE = illegal; win flags alongside.
        int[][][][] net = new int[2][64][64][64];
        boolean[][][][] won = new boolean[2][64][64][64];
        for (int[][][] a : net) for (int[][] b : a) for (int[] c : b) Arrays.fill(c, Integer.MIN_VALUE);
        List<List<Integer>> wonByRank = lists(8), drawnByRank = lists(8);
        int minWon = Integer.MAX_VALUE;
        String minWonFen = "";
        for (int p = 8; p < 56; p++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    if (wk == p || bk == p || wk == bk || adjacent(wk, bk)) continue;
                    for (int side = 0; side < 2; side++) {
                        boolean whiteToMove = side == 0;
                        if (whiteToMove && pawnAttacks(p, bk)) continue;
                        String fen = fen(wk, bk, p, 'P', whiteToMove);
                        Board board = new Board(fen);
                        int s = white(board, whiteToMove);
                        boolean win = Kpk.adjust(board.getAllOccupancy(), board.getWhiteKing(), board.getBlackKing(),
                                board.getWhitePawns(), board.getBlackPawns(), whiteToMove, 0) != 0;
                        net[side][p][wk][bk] = s;
                        won[side][p][wk][bk] = win;
                        (win ? wonByRank : drawnByRank).get(rank(p)).add(s);
                        if (win && s < minWon) { minWon = s; minWonFen = fen; }
                    }
                }
            }
        }
        System.out.println("== 1. network score in KPK, White's view, by the pawn's rank");
        System.out.println(header());
        for (int r = 2; r <= 7; r++) System.out.println(row("won  rank " + r, wonByRank.get(r)));
        System.out.println(row("won  all", flat(wonByRank)));
        for (int r = 2; r <= 7; r++) System.out.println(row("draw rank " + r, drawnByRank.get(r)));
        System.out.println(row("draw all", flat(drawnByRank)));
        List<Integer> allWon = flat(wonByRank);
        System.out.printf("won scored <= 0: %d; <= -400: %d; lowest %d at %s%n",
                allWon.stream().filter(v -> v <= 0).count(), allWon.stream().filter(v -> v <= -400).count(),
                minWon, minWonFen);

        // ---- 2. KQK ------------------------------------------------------------------------------------------
        List<Integer> kqk = new ArrayList<>(), kqkWhite = new ArrayList<>(), kqkBlack = new ArrayList<>();
        int minKqk = Integer.MAX_VALUE;
        String minKqkFen = "";
        long falls = 0, terminalKqk = 0;
        for (int q = 0; q < 64; q++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    if (q == wk || q == bk || wk == bk || adjacent(wk, bk)) continue;
                    for (int side = 0; side < 2; side++) {
                        boolean whiteToMove = side == 0;
                        if (whiteToMove && queenAttacks(q, bk, wk)) continue;        // Black would be in check
                        if (!whiteToMove && adjacent(bk, q) && !adjacent(wk, q)) { falls++; continue; }
                        String fen = fen(wk, bk, q, 'Q', whiteToMove);
                        Board board = new Board(fen);
                        if (new MovesGenerator(board).getActiveMoves(board.getActiveColor()).isEmpty()) {
                            terminalKqk++;
                            continue;
                        }
                        int s = white(board, whiteToMove);
                        kqk.add(s);
                        (whiteToMove ? kqkWhite : kqkBlack).add(s);
                        if (s < minKqk) { minKqk = s; minKqkFen = fen; }
                    }
                }
            }
        }
        System.out.println("== 2. network score in KQK, White's view (queen not simply taken, a legal move to play)");
        System.out.println(header());
        System.out.println(row("KQK all", kqk));
        System.out.println(row("KQK White to move", kqkWhite));
        System.out.println(row("KQK Black to move", kqkBlack));
        System.out.printf("left out: %d queen simply taken, %d mate or stalemate; lowest %d at %s%n",
                falls, terminalKqk, minKqk, minKqkFen);

        // ---- 3. promotions -----------------------------------------------------------------------------------
        // Pairs (pawn on the seventh, White to move, won) -> network score after the queen promotion.
        List<int[]> promo = new ArrayList<>();   // {p, wk, bk, after}
        long promoTerminal = 0;
        List<Integer> after = new ArrayList<>(), before = new ArrayList<>();
        for (int p = 8; p < 16; p++) {
            for (int wk = 0; wk < 64; wk++) {
                for (int bk = 0; bk < 64; bk++) {
                    if (net[0][p][wk][bk] == Integer.MIN_VALUE || !won[0][p][wk][bk]) continue;
                    int q = p - 8;
                    if (q == wk || q == bk || (adjacent(bk, q) && !adjacent(wk, q))) continue;
                    Board b = new Board(fen(wk, bk, q, 'Q', false));
                    if (new MovesGenerator(b).getActiveMoves(b.getActiveColor()).isEmpty()) { promoTerminal++; continue; }
                    int a = white(b, false);
                    promo.add(new int[]{p, wk, bk, a});
                    after.add(a);
                    before.add(net[0][p][wk][bk]);
                }
            }
        }
        System.out.println("== 3. promotions checked by KpkScale: network before (pawn on the seventh) and after (queen)");
        System.out.println(header());
        System.out.println(row("before", before));
        System.out.println(row("after", after));
        List<Integer> gap = new ArrayList<>();
        for (int i = 0; i < before.size(); i++) gap.add(after.get(i) - before.get(i));
        System.out.println(row("after - before", gap));
        System.out.printf("promotions %d, left out as mate or stalemate at once %d%n", promo.size(), promoTerminal);
        int minAfter = after.stream().mapToInt(Integer::intValue).min().orElse(0);

        // ---- 4. candidates -----------------------------------------------------------------------------------
        System.out.printf("== 4. bounds: lowest KQK %d, lowest queen ending after a checked promotion %d. No positive"
                + " won score lies below every queen ending.%n", minKqk, minAfter);
        int[] cut = {0, 100, 200, 300, 350, 400, 500};
        StringBuilder cdf = new StringBuilder("queen endings after a checked promotion scored below:");
        for (int c : cut) cdf.append(String.format(" %d: %d", c, after.stream().filter(v -> v < c).count()));
        System.out.println(cdf);
        promo.stream().sorted((x, y) -> Integer.compare(x[3], y[3])).limit(5).forEach(e -> System.out.printf(
                "  low queen ending after promotion: %+d at %s%n", e[3], fen(e[1], e[2], e[0] - 8, 'Q', false)));
        System.out.println("== 5. candidate scores for exact wins (draws 0 in every candidate)");
        List<Candidate> candidates = new ArrayList<>(List.of(
                new Candidate("C0 network alone (develop; draws-only variant for wins)", (s, r) -> s),
                new Candidate("C1 network + 400 (approved variant)", (s, r) -> s + 400),
                new Candidate("C2 network, floor 301", (s, r) -> Math.max(301, s))));
        for (int base : new int[]{1, 301}) {
            for (int step : new int[]{0, 10, 20, 50}) {
                candidates.add(new Candidate(String.format("R  %d + %d * (rank - 2), network not used", base, step),
                        (s, r) -> base + step * (r - 2)));
            }
        }
        for (int cap : new int[]{350, 400, 500}) {
            candidates.add(new Candidate(String.format("K  network clamped to [301, %d]", cap),
                    (s, r) -> Math.max(301, Math.min(cap, s))));
        }
        for (Candidate c : candidates) {
            long nonPositive = 0, inversions = 0, wonMax = Integer.MIN_VALUE, wonMin = Integer.MAX_VALUE;
            long advCompared = 0, advViolations = 0, advComparedAll = 0, advViolationsAll = 0;
            int maxAbs = 0;
            for (int side = 0; side < 2; side++) {
                for (int p = 8; p < 56; p++) {
                    for (int wk = 0; wk < 64; wk++) {
                        for (int bk = 0; bk < 64; bk++) {
                            int s = net[side][p][wk][bk];
                            if (s == Integer.MIN_VALUE || !won[side][p][wk][bk]) continue;
                            int v = c.f.apply(s, rank(p));
                            if (v <= 0) nonPositive++;
                            wonMax = Math.max(wonMax, v);
                            wonMin = Math.min(wonMin, v);
                            maxAbs = Math.max(maxAbs, Math.abs(v));
                            int up = p - 8;                                  // one rank further (a8 = 0)
                            if (up >= 8 && net[side][up][wk][bk] != Integer.MIN_VALUE && won[side][up][wk][bk]) {
                                int w = c.f.apply(net[side][up][wk][bk], rank(up));
                                advComparedAll++;
                                if (w <= v) advViolationsAll++;
                                if (rank(up) >= 6) {                         // KpkTest: steps to the sixth or seventh
                                    advCompared++;
                                    if (w <= v) advViolations++;
                                }
                            }
                        }
                    }
                }
            }
            for (int[] e : promo) {
                if (c.f.apply(net[0][e[0]][e[1]][e[2]], 7) > e[3]) inversions++;
            }
            System.out.printf("%s%n  won <= 0: %d | won min %d max %d | inversions %d of %d | below every queen ending"
                            + " (max won %d < lowest KQK %d): %s | advance to 6th/7th not raising: %d of %d (all ranks %d"
                            + " of %d) | largest |score| %d, tablebase and mate range from %d%n",
                    c.name, nonPositive, wonMin, wonMax, inversions, promo.size(), wonMax, minKqk, wonMax < minKqk,
                    advViolations, advCompared, advViolationsAll, advComparedAll, maxAbs, 100_000 - 2 * 128);
        }
    }

    record Candidate(String name, Score f) {}

    interface Score { int apply(int network, int rank); }

    /** The network's score from White's view. */
    static int white(Board board, boolean whiteToMove) {
        eval.reset(board);
        int s = eval.evaluate(board);
        return whiteToMove ? s : -s;
    }

    /** Rank of a white pawn on p (a8 = 0): 7 for p in 8..15, 2 for p in 48..55. */
    static int rank(int p) { return 8 - p / 8; }

    static List<List<Integer>> lists(int n) {
        List<List<Integer>> l = new ArrayList<>();
        for (int i = 0; i < n; i++) l.add(new ArrayList<>());
        return l;
    }

    static List<Integer> flat(List<List<Integer>> l) {
        List<Integer> out = new ArrayList<>();
        l.forEach(out::addAll);
        return out;
    }

    static String header() {
        return String.format("%-28s %8s %6s %6s %6s %6s %6s %6s %6s %6s", "group", "count", "min", "p1", "p5",
                "median", "p95", "p99", "max", "<=0");
    }

    static String row(String name, List<Integer> values) {
        int[] v = values.stream().mapToInt(Integer::intValue).sorted().toArray();
        if (v.length == 0) return String.format("%-28s %8d", name, 0);
        long nonPositive = Arrays.stream(v).filter(x -> x <= 0).count();
        return String.format("%-28s %8d %6d %6d %6d %6d %6d %6d %6d %6d", name, v.length, v[0], q(v, 0.01), q(v, 0.05),
                q(v, 0.5), q(v, 0.95), q(v, 0.99), v[v.length - 1], nonPositive);
    }

    static int q(int[] sorted, double f) { return sorted[(int) Math.floor(f * (sorted.length - 1))]; }

    static boolean adjacent(int a, int b) {
        return Math.abs(a / 8 - b / 8) <= 1 && Math.abs(a % 8 - b % 8) <= 1;
    }

    /** A white pawn on p (a8 = 0) attacks the squares one rank up (lower index) and one file aside. */
    static boolean pawnAttacks(int p, int sq) {
        return sq / 8 == p / 8 - 1 && Math.abs(sq % 8 - p % 8) == 1;
    }

    /** Does a queen on q attack sq, with the only possible blocker on block? */
    static boolean queenAttacks(int q, int sq, int block) {
        int dr = Integer.signum(sq / 8 - q / 8), df = Integer.signum(sq % 8 - q % 8);
        int rd = Math.abs(sq / 8 - q / 8), fd = Math.abs(sq % 8 - q % 8);
        if (!(rd == 0 || fd == 0 || rd == fd)) return false;
        for (int r = q / 8 + dr, f = q % 8 + df; r != sq / 8 || f != sq % 8; r += dr, f += df) {
            if (r * 8 + f == block) return false;
        }
        return true;
    }

    static String fen(int wk, int bk, int x, char piece, boolean whiteToMove) {
        char[] b = new char[64];
        Arrays.fill(b, '1');
        b[wk] = 'K';
        b[bk] = 'k';
        b[x] = piece;
        StringBuilder s = new StringBuilder();
        for (int r = 0; r < 8; r++) {
            int empty = 0;
            for (int f = 0; f < 8; f++) {
                char c = b[r * 8 + f];
                if (c == '1') { empty++; continue; }
                if (empty > 0) { s.append(empty); empty = 0; }
                s.append(c);
            }
            if (empty > 0) s.append(empty);
            if (r < 7) s.append('/');
        }
        return s + (whiteToMove ? " w - - 0 1" : " b - - 0 1");
    }
}
