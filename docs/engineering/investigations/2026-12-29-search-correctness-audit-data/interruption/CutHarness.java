package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.*;
import java.util.function.BooleanSupplier;

/** Fault injection: cut a search at every node budget / poll index and check invariants. */
public class CutHarness {
    record Pos(String name, String fen, String moves, int multiPV, String searchMoves) {}

    static final Pos[] POSITIONS = {
        new Pos("startpos", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "", 1, ""),
        new Pos("kiwipete", "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "", 1, ""),
        new Pos("cpw3-endgame", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "", 1, ""),
        new Pos("cpw4-incheck", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", "", 1, ""),
        new Pos("cpw5-promo", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", "", 3, ""),
        new Pos("ep", "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3", "", 3, ""),
        new Pos("promo-both", "8/P1k5/8/8/8/8/6pp/4K3 w - - 0 1", "", 1, ""),
        new Pos("kbnk", "8/8/8/4k3/8/8/3KBN2/8 w - - 0 1", "", 1, ""),
        new Pos("near50", "8/8/4k3/8/8/4K3/4R3/8 w - - 96 80", "", 1, ""),
        new Pos("rep-history", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
                "g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1", 1, ""),
        new Pos("mate1", "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", "", 3, ""),
        new Pos("check-few", "4k3/8/8/8/8/8/3q4/4K2R w K - 0 1", "", 1, ""),
        new Pos("searchmoves", "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3", "", 3,
                "g8f6 f8c5 d7d6"),
        new Pos("mated-in-few", "6k1/1b3p1p/1p4p1/1P6/P7/2b5/4rPPP/2R3K1 w - - 0 22", "", 1, ""),
    };

    static NnueNetwork NET;
    static int failures = 0;

    static void fail(String msg) {
        failures++;
        if (failures <= 40) System.out.println("FAIL " + msg);
    }

    static String uci(Move m) {
        String s = "" + (char) ('a' + m.startSquare % 8) + (8 - m.startSquare / 8)
                + (char) ('a' + m.targetSquare % 8) + (8 - m.targetSquare / 8);
        if (m.reaction != null && m.reaction.startsWith("promote-")) s += m.reaction.charAt(8);
        return s;
    }

    static List<Move> legal(Board b) {
        return new MovesGenerator(b).getActiveMoves(b.getActiveColor());
    }

    static Move find(Board b, String u) {
        for (Move m : legal(b)) if (uci(m).equals(u)) return m;
        return null;
    }

    static Board build(Pos p) throws Exception {
        Board b = new Board(p.fen());
        if (!p.moves().isEmpty()) {
            for (String u : p.moves().split(" ")) {
                Move m = find(b, u);
                if (m == null) throw new IllegalStateException(u);
                b.makeMove(m);
            }
        }
        // as the UCI layer does: a snapshot with history, searched in search mode
        return b.snapshotForSearch().newBoard();
    }

    static String digest(Board b) throws Exception {
        StringBuilder sb = new StringBuilder();
        int zsp = 0;
        for (Field f : Board.class.getDeclaredFields()) if (f.getName().equals("zobristSP")) { f.setAccessible(true); zsp = f.getInt(b); }
        for (Field f : Board.class.getDeclaredFields()) {
            if (java.lang.reflect.Modifier.isStatic(f.getModifiers())) continue;
            String n = f.getName();
            if (n.equals("unmakePool") || n.equals("legalityMakes") || n.startsWith("attacked")) continue;
            f.setAccessible(true);
            Object v = f.get(b);
            sb.append(n).append('=');
            if (v instanceof long[] a) sb.append(Arrays.toString(n.equals("zobristStack") ? Arrays.copyOf(a, zsp) : a));
            else if (v instanceof int[] a) sb.append(Arrays.toString(a));
            else if (v instanceof boolean[] a) sb.append(Arrays.toString(a));
            else sb.append(v);
            sb.append(';');
        }
        return sb.toString();
    }

    static Searcher newSearcher(boolean nnue, Pos p, TranspositionTable tt) {
        Searcher s = new Searcher();
        if (tt != null) s.setSharedTranspositionTable(tt); else s.setTranspositionTableSizeMb(4);
        if (nnue) s.setEvaluatorStrategy(new NnueEvaluator(NET));
        s.setMultiPV(p.multiPV());
        return s;
    }

    static void applySearchMoves(Searcher s, Pos p, Board b) {
        if (!p.searchMoves().isEmpty()) {
            List<Move> l = new ArrayList<>();
            for (String u : p.searchMoves().split(" ")) l.add(find(b, u));
            s.setSearchMoves(l);
        }
    }

    static void checkLine(Board b, List<Move> line, String ctx) {
        Board c = new Board(b.toFen());
        for (Move m : line) {
            Move f = find(c, uci(m));
            if (f == null) { fail(ctx + " illegal pv move " + uci(m) + " in line " + line.stream().map(CutHarness::uci).toList()); return; }
            c.makeMove(f);
        }
    }

    static void checkResult(Board b, Pos p, SearchResult r, List<IterationInfo> infos, String ctx) {
        List<Move> lm = legal(b);
        if (!p.searchMoves().isEmpty()) lm.removeIf(m -> !p.searchMoves().contains(uci(m)));
        if (r.bestMove() == null) {
            if (!lm.isEmpty()) fail(ctx + " null bestmove with legal moves");
        } else {
            String u = uci(r.bestMove());
            if (lm.stream().noneMatch(m -> uci(m).equals(u))) fail(ctx + " illegal/excluded bestmove " + u);
        }
        List<Move> pv = r.principalVariation();
        if (!pv.isEmpty()) {
            checkLine(b, pv, ctx + " result");
            if (r.bestMove() != null && !uci(pv.get(0)).equals(uci(r.bestMove())))
                fail(ctx + " pv[0]=" + uci(pv.get(0)) + " != bestmove " + uci(r.bestMove()));
        }
        if (Math.abs(r.scoreCp()) > Searcher.MATE_SCORE) fail(ctx + " score " + r.scoreCp());
        for (IterationInfo i : infos) {
            checkLine(b, i.pv(), ctx + " info d" + i.depth());
            if (Math.abs(i.scoreCp()) > Searcher.MATE_SCORE && !i.discarded()) fail(ctx + " info score " + i.scoreCp());
        }
    }

    static void checkEval(Searcher s, Board b, String ctx) throws Exception {
        Field f = Searcher.class.getDeclaredField("evaluator");
        f.setAccessible(true);
        if (f.get(s) instanceof NnueEvaluator ne) {
            var d = ne.verifyAgainstRebuild(b);
            if (!d.matches()) fail(ctx + " accumulator mismatch " + d);
        }
    }

    /** mode: "budget" = searchNodes(N); "stop" = external stop that fires at the K-th poll and stays up;
     *  "uci" = budget plus stop supplier that also reads isExhausted (the UCI lambda). */
    static SearchResult run(Searcher s, Board b, String mode, long n, List<IterationInfo> infos) {
        Searcher.IterationListener l = infos::add;
        if (mode.equals("stop")) {
            long[] polls = {0};
            BooleanSupplier stop = () -> ++polls[0] >= n;
            return s.iterativeDeepening(b, 127, stop, stop, l);
        }
        SearchNodeBudget budget = SearchNodeBudget.unshared(n);
        s.setNodeBudget(budget);
        try {
            BooleanSupplier stop = mode.equals("uci") ? budget::isExhausted : () -> false;
            return s.iterativeDeepening(b, 127, stop, stop, l);
        } finally {
            s.setNodeBudget(null);
        }
    }

    public static void main(String[] args) throws Exception {
        NET = NnueNetwork.load(Path.of("@WORK@/wt/c3/networks/empyrean-1/empyrean-1.nnue"));
        String evalName = args[0];               // classical | nnue
        String mode = args[1];                   // budget | stop | uci
        int dense = Integer.parseInt(args[2]);   // every N in 1..dense
        int extraStride = Integer.parseInt(args[3]); // then every stride up to max
        int max = Integer.parseInt(args[4]);
        boolean shared = args.length > 5 && args[5].equals("reuse");
        String only = args.length > 6 ? args[6] : "";
        boolean nnue = evalName.equals("nnue");
        long cuts = 0, follow = 0;
        for (Pos p : POSITIONS) {
            if (!only.isEmpty() && !only.contains("," + p.name() + ",")) continue;
            long t0 = System.nanoTime();
            Board board = build(p);
            String before = digest(board);
            Searcher reused = null;
            TranspositionTable reusedTt = null;
            if (shared) {
                reusedTt = new TranspositionTable(1);
                reused = newSearcher(nnue, p, reusedTt);
                applySearchMoves(reused, p, board);
            }
            long posCuts = 0;
            for (long n = 1; n <= max; n += (n < dense ? 1 : extraStride)) {
                Searcher s = shared ? reused : newSearcher(nnue, p, null);
                if (!shared) applySearchMoves(s, p, board);
                List<IterationInfo> infos = new ArrayList<>();
                String ctx = p.name() + " " + evalName + " " + mode + " n=" + n;
                SearchResult r;
                try {
                    r = run(s, board, mode, n, infos);
                } catch (Throwable t) {
                    fail(ctx + " threw " + t);
                    t.printStackTrace();
                    break;
                }
                posCuts++;
                String after = digest(board);
                if (!after.equals(before)) { fail(ctx + " board changed\n " + before + "\n " + after); break; }
                checkEval(s, board, ctx);
                checkResult(board, p, r, infos, ctx);
                // follow-up full search from the resulting table and histories
                if (n % 7 == 3 || n < 64) {
                    List<IterationInfo> fi = new ArrayList<>();
                    SearchResult fr = s.iterativeDeepening(board, 4, () -> false, () -> false, fi::add);
                    follow++;
                    checkResult(board, p, fr, fi, ctx + " followup");
                    if (fr.aborted() || fr.depthReached() < 1) fail(ctx + " followup aborted " + fr);
                    if (!digest(board).equals(before)) fail(ctx + " followup board changed");
                }
                if (shared && n % 500 == 0) reusedTt.incrementGeneration();
            }
            cuts += posCuts;
            System.out.printf("pos %-14s cuts=%d %.1fs failures=%d%n", p.name(), posCuts, (System.nanoTime() - t0) / 1e9, failures);
        }
        System.out.printf("TOTAL eval=%s mode=%s reuse=%b cuts=%d followups=%d failures=%d%n", evalName, mode, shared, cuts, follow, failures);
    }
}
