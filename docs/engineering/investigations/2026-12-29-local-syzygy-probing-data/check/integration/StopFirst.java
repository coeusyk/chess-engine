import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.BufferedReader;
import java.io.InputStreamReader;

/** A search that is stopped before its first iteration: what it answers, per FEN on stdin. */
public class StopFirst {
    public static void main(String[] args) throws Exception {
        SyzygyTables tables = SyzygyTables.open(args[0]);
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String fen = in.readLine(); fen != null; fen = in.readLine()) {
            Searcher s = new Searcher();
            s.setSyzygyProber(new LocalSyzygyProber(tables, true));
            var r = s.iterativeDeepening(new Board(fen), 4, () -> true, () -> true, null);
            var m = r.bestMove();
            String uci = "" + (char) ('a' + m.startSquare % 8) + (8 - m.startSquare / 8)
                    + (char) ('a' + m.targetSquare % 8) + (8 - m.targetSquare / 8) + (m.reaction == null || !m.reaction.startsWith("promote-") ? "" : m.reaction.substring(8));
            System.out.println(fen + "|" + uci);
        }
    }
}
