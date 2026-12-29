import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.lang.management.ManagementFactory;
import java.nio.file.*;
import java.util.*;

/** Bytes allocated by probes once the tables are mapped. args: path posFile */
public class A {
    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Paths.get(args[1]));
        List<Board> boards = new ArrayList<>();
        List<String> tags = new ArrayList<>();
        for (int i = 0; i < lines.size(); i += 7) {
            String[] p = lines.get(i).split("\\|");
            Board b = new Board(p[0]);
            b.setSearchMode(true);
            boards.add(b);
            tags.add(p[1]);
        }
        Board[] arr = boards.toArray(new Board[0]);
        SyzygyProbe probe = new SyzygyProbe(SyzygyTables.open(args[0]));
        com.sun.management.ThreadMXBean mx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        long self = Thread.currentThread().threadId();
        long sink = 0;
        for (int pass = 0; pass < 6; pass++) {
            long before = mx.getThreadAllocatedBytes(self);
            long t0 = System.nanoTime();
            for (int i = 0; i < arr.length; i++) sink += probe.wdl(arr[i]);
            long t1 = System.nanoTime();
            long mid = mx.getThreadAllocatedBytes(self);
            for (int i = 0; i < arr.length; i++) sink += probe.dtz(arr[i]);
            long t2 = System.nanoTime();
            long after = mx.getThreadAllocatedBytes(self);
            System.out.printf("pass %d n=%d wdl bytes=%d (%.3f/probe, %.0f ns) dtz bytes=%d (%.3f/probe, %.0f ns)%n",
                    pass, arr.length, mid - before, (mid - before) / (double) arr.length, (t1 - t0) / (double) arr.length,
                    after - mid, (after - mid) / (double) arr.length, (t2 - t1) / (double) arr.length);
        }
        System.out.println("sink " + sink);
    }
}
