import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.File;
import java.nio.file.*;
import java.util.*;

/** Open, probe every material, drop the object; watch mappings, descriptors and memory. */
public class L {
    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Paths.get(args[1]));
        Map<String, String> one = new LinkedHashMap<>();
        for (String l : lines) {
            String[] p = l.split("\\|");
            if (p[1].equals("rand")) one.putIfAbsent(p[2], p[0]);
        }
        List<Board> boards = new ArrayList<>();
        for (String f : one.values()) {
            Board b = new Board(f);
            b.setSearchMode(true);
            boards.add(b);
        }
        int rounds = Integer.parseInt(args[2]);
        for (int r = 0; r <= rounds; r++) {
            SyzygyTables t = SyzygyTables.open(args[0]);
            SyzygyProbe p = new SyzygyProbe(t);
            long sum = 0;
            for (Board b : boards) sum += p.wdl(b) + (long) p.dtz(b);
            if (r % (rounds / 6) == 0) {
                System.out.println("round " + r + " maps=" + Files.readAllLines(Paths.get("/proc/self/maps")).stream().filter(s -> s.contains(".rtb")).count()
                        + " fds=" + new File("/proc/self/fd").list().length
                        + " heapUsedMB=" + (Runtime.getRuntime().totalMemory() - Runtime.getRuntime().freeMemory()) / (1 << 20)
                        + " sum=" + sum);
            }
        }
        System.gc();
        Thread.sleep(1500);
        System.out.println("after gc maps=" + Files.readAllLines(Paths.get("/proc/self/maps")).stream().filter(s -> s.contains(".rtb")).count());
    }
}
