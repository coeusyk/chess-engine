package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** c4 investigation: colour mirror identity of the whole search at fixed depth. */
public final class C4Mirror {
    static NnueNetwork net;

    static String sq(int s) {
        return "" + (char) ('a' + s % 8) + (8 - s / 8);
    }

    static String uci(Move m, boolean mirrored) {
        if (m == null) return "none";
        int f = m.startSquare, t = m.targetSquare;
        if (mirrored) { f ^= 56; t ^= 56; }
        String s = sq(f) + sq(t);
        if (m.reaction != null && m.reaction.startsWith("promote-")) s += m.reaction.charAt(8);
        return s;
    }

    static String line(List<Move> pv, boolean mirrored) {
        StringBuilder sb = new StringBuilder();
        for (Move m : pv) sb.append(uci(m, mirrored)).append(' ');
        return sb.toString().trim();
    }

    static Searcher searcher(SearchSwitches sw) throws Exception {
        Searcher s = new Searcher(true, true, true, true, true, true, sw);
        s.setTranspositionTableSizeMb(256);
        if (net != null) s.setEvaluatorStrategy(new NnueEvaluator(net));
        return s;
    }

    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        int depth = Integer.parseInt(args[1]);
        String eval = args[2];
        int from = Integer.parseInt(args[3]);
        int to = Integer.parseInt(args[4]);
        if (eval.equals("nnue")) {
            net = NnueNetwork.load(Path.of("@WORK@/wt/c4/networks/empyrean-1/empyrean-1.nnue"));
        }
        SearchSwitches sw = SearchSwitches.current();
        int same = 0, total = 0;
        long budget = Long.getLong("c4.seconds", 70) * 1_000_000_000L, t0 = System.nanoTime();
        int i = from;
        for (; i < Math.min(to, lines.size()); i++) {
            if (System.nanoTime() - t0 > budget) break;
            String[] p = lines.get(i).split("\t");
            Board a = new Board(p[1]);
            Board b = new Board(p[2]);
            SearchResult ra = searcher(sw).searchDepth(a, depth);
            SearchResult rb = searcher(sw).searchDepth(b, depth);
            total++;
            String la = line(ra.principalVariation(), false), lb = line(rb.principalVariation(), true);
            boolean ok = ra.scoreCp() == rb.scoreCp() && ra.nodesVisited() == rb.nodesVisited()
                    && ra.quiescenceNodes() == rb.quiescenceNodes()
                    && uci(ra.bestMove(), false).equals(uci(rb.bestMove(), true)) && la.equals(lb);
            if (ok) same++;
            else System.out.printf("DIFF %d %s score %d/%d nodes %d/%d q %d/%d move %s/%s pv [%s]/[%s] fen %s%n",
                    i, p[0], ra.scoreCp(), rb.scoreCp(), ra.nodesVisited(), rb.nodesVisited(),
                    ra.quiescenceNodes(), rb.quiescenceNodes(), uci(ra.bestMove(), false), uci(rb.bestMove(), true),
                    la, lb, p[1]);
        }
        System.out.printf("SUMMARY eval=%s depth=%d range=%d..%d identical=%d of %d%n", eval, depth, from, i, same, total);
    }
}
