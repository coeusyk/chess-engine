package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** c4: positions where production and delta-off searches disagree by a lot. args: tsv minDepth maxDepth gap */
public final class C4Scan {
    static Searcher mk(boolean deltaOff) {
        Searcher s = new Searcher(true, true, true, true, true, true,
                deltaOff ? SearchSwitches.withOff(SearchSwitches.Feature.Q_DELTA) : SearchSwitches.production());
        s.setTranspositionTableSizeMb(1);
        return s;
    }

    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        int lo = Integer.parseInt(args[1]), hi = Integer.parseInt(args[2]), gap = Integer.parseInt(args[3]);
        long t0 = System.nanoTime();
        int n = 0, hits = 0;
        for (String line : lines) {
            if (System.nanoTime() - t0 > 100_000_000_000L) break;
            String[] p = line.split("\t");
            Board b = new Board(p[1]);
            if (b.getWhiteQueens() == 0 || b.getBlackQueens() == 0) continue;
            n++;
            for (int d = lo; d <= hi; d++) {
                SearchResult a = mk(false).searchDepth(new Board(p[1]), d);
                SearchResult o = mk(true).searchDepth(new Board(p[1]), d);
                boolean sameMove = C4Mirror.uci(a.bestMove(), false).equals(C4Mirror.uci(o.bestMove(), false));
                if (Math.abs(a.scoreCp() - o.scoreCp()) >= gap && !sameMove && Math.abs(a.scoreCp()) < 5000 && Math.abs(o.scoreCp()) < 5000) {
                    System.out.println("HIT d=" + d + " prod " + C4Mirror.uci(a.bestMove(), false) + " " + a.scoreCp()
                            + " [" + C4Mirror.line(a.principalVariation(), false) + "] off " + C4Mirror.uci(o.bestMove(), false) + " "
                            + o.scoreCp() + " fen " + p[1]);
                    hits++;
                    break;
                }
            }
        }
        System.out.println("positions=" + n + " hits=" + hits);
    }
}
