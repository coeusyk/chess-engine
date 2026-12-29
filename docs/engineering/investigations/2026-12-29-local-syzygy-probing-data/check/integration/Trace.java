import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.syzygy.*;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicLong;

/** A probe that runs in full and then says "no answer" must leave the search, NNUE accumulators included, as it was. */
public class Trace {
    public static void main(String[] args) throws Exception {
        SyzygyTables tables = SyzygyTables.open(args[0]);
        NnueNetwork net = NnueNetwork.load(Path.of(args[1]));
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        AtomicLong probes = new AtomicLong(), answered = new AtomicLong();
        int n = 0, diff = 0;
        for (String f = in.readLine(); f != null; f = in.readLine()) {
            String fen = f.split("\\|")[0];
            String[] out = new String[2];
            for (int i = 0; i < 2; i++) {
                Searcher s = new Searcher();
                s.setEvaluatorStrategy(new NnueEvaluator(net));
                if (i == 1) {
                    LocalSyzygyProber real = new LocalSyzygyProber(tables, true);
                    s.setSyzygyProber(new SyzygyProber() {
                        public WDLResult probeWDL(Board b) {
                            probes.incrementAndGet();
                            if (real.probeWDL(b).valid()) answered.incrementAndGet();
                            return WDLResult.INVALID;
                        }
                        public DTZResult probeDTZ(Board b) { return DTZResult.INVALID; }
                        public boolean isAvailable() { return true; }
                        public int getPieceLimit() { return real.getPieceLimit(); }
                        public boolean allowsInteriorProbing() { return true; }
                    });
                }
                var r = s.iterativeDeepening(new Board(fen).snapshotForSearch().newBoard(), 8);
                out[i] = r.nodesVisited() + " " + r.quiescenceNodes() + " " + r.scoreCp() + " " + r.principalVariation().size();
            }
            n++;
            if (!out[0].equals(out[1])) { diff++; if (diff < 4) System.out.println(fen + " " + out[0] + " / " + out[1]); }
        }
        System.out.println("positions " + n + " different " + diff + " probes " + probes + " answered " + answered);
    }
}
