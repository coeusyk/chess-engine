import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;
import java.nio.file.*;

public class Scan {
    public static void main(String[] args) throws Exception {
        Repro.PyProber p = new Repro.PyProber();
        p.dtz = false;
        for (String fen : Files.readAllLines(Path.of(args[0]))) {
            int depth = 6;
            Searcher alone = new Searcher();
            alone.setSharedTranspositionTable(new TranspositionTable(16));
            alone.setSyzygyProber(p);
            SearchResult a = alone.searchDepth(new Board(fen), depth);
            TranspositionTable tt = new TranspositionTable(16);
            Searcher helper = new Searcher();
            helper.setSharedTranspositionTable(tt);
            helper.searchDepth(new Board(fen), depth + 2);
            Searcher main = new Searcher();
            main.setSharedTranspositionTable(tt);
            main.setSyzygyProber(p);
            SearchResult b = main.searchDepth(new Board(fen), depth);
            boolean differ = a.scoreCp() != b.scoreCp();
            String truth = p.ask("WDL", new Board(fen));
            if (differ) {
                System.out.println("DIFF " + fen + " truth wdl=" + truth + " | alone " + Repro.uci(a.bestMove()) + " " + a.scoreCp()
                        + " | after helper " + Repro.uci(b.bestMove()) + " " + b.scoreCp());
            }
        }
        System.out.println("scan done");
    }
}
