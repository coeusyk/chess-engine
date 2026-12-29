import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

/** 8 threads against tables that nothing has touched yet. args: path posFile iterations positions */
public class T {
    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Paths.get(args[1]));
        int want = Integer.parseInt(args[3]);
        Random rng = new Random(91);
        List<String> fens = new ArrayList<>();
        for (int i = 0; i < want; i++) fens.add(lines.get(rng.nextInt(lines.size())).split("\\|")[0]);
        SyzygyProbe ref = new SyzygyProbe(SyzygyTables.open(args[0]));
        int[] w = new int[want], d = new int[want];
        for (int i = 0; i < want; i++) {
            Board b = new Board(fens.get(i));
            b.setSearchMode(true);
            w[i] = ref.wdl(b);
            d[i] = ref.dtz(b);
        }
        int iterations = Integer.parseInt(args[2]);
        ExecutorService pool = Executors.newFixedThreadPool(8);
        long bad = 0, total = 0;
        int errors = 0;
        Board[][] boards = new Board[8][want];
        for (int t = 0; t < 8; t++) {
            for (int i = 0; i < want; i++) {
                boards[t][i] = new Board(fens.get(i));
                boards[t][i].setSearchMode(true);
            }
        }
        for (int it = 0; it < iterations; it++) {
            SyzygyTables shared = SyzygyTables.open(args[0]);
            CyclicBarrier go = new CyclicBarrier(8);
            List<Future<Integer>> jobs = new ArrayList<>();
            for (int t = 0; t < 8; t++) {
                int id = t;
                boolean sameOrder = it % 2 == 0;
                int seed = it * 8 + (sameOrder ? 0 : t);
                jobs.add(pool.submit(() -> {
                    SyzygyProbe p = new SyzygyProbe(shared);
                    List<Integer> order = new ArrayList<>();
                    for (int i = 0; i < want; i++) order.add(i);
                    Collections.shuffle(order, new Random(seed));
                    go.await();
                    int wrong = 0;
                    for (int i : order) {
                        Board b = boards[id][i];
                        if (p.wdl(b) != w[i] || p.dtz(b) != d[i]) wrong++;
                    }
                    return wrong;
                }));
            }
            for (Future<Integer> f : jobs) {
                try {
                    bad += f.get(120, TimeUnit.SECONDS);
                    total += want;
                } catch (ExecutionException e) {
                    if (errors++ < 3) e.printStackTrace();
                }
            }
            if (it % 5 == 4) System.gc();
        }
        pool.shutdown();
        System.out.println("iterations=" + iterations + " comparisons=" + total + " wrong=" + bad + " exceptions=" + errors);
    }
}
