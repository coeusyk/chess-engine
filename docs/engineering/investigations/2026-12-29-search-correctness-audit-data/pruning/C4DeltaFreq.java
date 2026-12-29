package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** c4: how often the node level big delta return hides a value above alpha. args: tsv depth maxPositions */
public final class C4DeltaFreq {
    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        int depth = Integer.parseInt(args[1]);
        long[] probe = new long[4];
        long t0 = System.nanoTime();
        int done = 0;
        long q = 0;
        for (int i = 0; i < lines.size() && done < Integer.parseInt(args[2]); i++) {
            String[] p = lines.get(i).split("\t");
            if (!p[0].equals("real")) continue;
            if (System.nanoTime() - t0 > 90_000_000_000L) break;
            Searcher s = new Searcher();
            s.setTranspositionTableSizeMb(64);
            Searcher.C4_SIDE = new Searcher(true, true, true, true, true, true,
                    SearchSwitches.withOff(SearchSwitches.Feature.Q_DELTA));
            Searcher.C4_DELTA_PROBE = probe;
            SearchResult r = s.searchDepth(new Board(p[1]), depth);
            q += r.quiescenceNodes();
            done++;
        }
        System.out.println("positions=" + done + " depth=" + depth + " qnodes=" + q + " bigDeltaReturns=" + probe[0]
                + " queenCaptureAvailable=" + probe[3] + " returnsAboveAlphaAnyMove=" + probe[2]);
    }
}
