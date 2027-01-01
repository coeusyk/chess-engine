import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;

/** Bytes allocated per interior WDL probe on search-mode boards, after warm-up. */
public class Alloc {
    public static void main(String[] args) throws Exception {
        SyzygyTables tables = SyzygyTables.open(args[0]);
        LocalSyzygyProber prober = new LocalSyzygyProber(tables, true);
        ArrayList<Board> boards = new ArrayList<>();
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String fen = in.readLine(); fen != null; fen = in.readLine()) {
            boards.add(new Board(fen.split("\\|")[0]).snapshotForSearch().newBoard());
        }
        var mx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        long sink = 0;
        for (int round = 0; round < 60; round++) {
            long before = mx.getCurrentThreadAllocatedBytes();
            for (int i = 0; i < boards.size(); i++) sink += prober.probeWDL(boards.get(i)).valid() ? 1 : 0;
            long bytes = mx.getCurrentThreadAllocatedBytes() - before;
            if (round % 20 == 19) System.out.println("round " + round + " bytes/probe " + (double) bytes / boards.size());
        }
        System.out.println(sink);
    }
}
