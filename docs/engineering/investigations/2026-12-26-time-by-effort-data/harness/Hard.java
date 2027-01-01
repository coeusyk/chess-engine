import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.notation.SanConverter;
import coeusyk.game.chess.core.search.SearchNodeBudget;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;

import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Simulator check: the production search cut by a node budget, Classical, one thread.
 * Args: input.tsv with id TAB fen TAB budget. Prints id TAB move.
 */
public final class Hard {
    public static void main(String[] args) throws Exception {
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            String[] f = line.split("\t");
            Searcher s = new Searcher();
            s.setContempt(0);
            s.setTranspositionTableSizeMb(16);
            s.setPawnHashSizeMb(1);
            s.setNodeBudget(SearchNodeBudget.unshared(Long.parseLong(f[2])));
            SearchResult r = s.iterativeDeepening(new Board(f[1]), 100, () -> false);
            System.out.println(f[0] + "\t" + SanConverter.toUci(r.bestMove()));
        }
    }
}
