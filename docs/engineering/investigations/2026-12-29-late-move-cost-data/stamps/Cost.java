package coeusyk.game.chess.core.search;
import coeusyk.game.chess.core.eval.*;
public class Cost {
    static Object sink;
    static void t(String n, Runnable r) {
        for (int i = 0; i < 300; i++) r.run();
        long[] v = new long[200];
        for (int i = 0; i < v.length; i++) { try { Thread.sleep(4); } catch (InterruptedException e) { } long a = System.nanoTime(); r.run(); v[i] = System.nanoTime() - a; }
        java.util.Arrays.sort(v); System.out.printf("%-34s median %6.0f us  p90 %6.0f%n", n, v[100] / 1e3, v[180] / 1e3);
    }
    public static void main(String[] a) {
        TranspositionTable shared = new TranspositionTable(16);
        t("new Searcher + shared table", () -> { Searcher s = new Searcher(); s.setSharedTranspositionTable(shared); sink = s; });
        t("  reduction table", () -> { int[][] r = new int[128][218]; double d = 1.7; for (int i = 1; i < 128; i++) for (int j = 1; j < 218; j++) r[i][j] = Math.max(1, (int) (1.0 + (Math.log(i) * Math.log(j)) / d)); sink = r; });
        t("  private table of 1 MiB", () -> sink = new TranspositionTable(1));
        t("  ClassicalEvaluator", () -> sink = new ClassicalEvaluator());
        t("  second pawn table", () -> { ClassicalEvaluator c = new ClassicalEvaluator(); c.setPawnHashSizeMb(1); sink = c; });
        double[] ln = new double[218]; for (int i = 1; i < 218; i++) ln[i] = Math.log(i);
        t("  reductions, logarithms kept", () -> { int[][] r = new int[128][218]; double d = 1.7; for (int i = 1; i < 128; i++) for (int j = 1; j < 218; j++) r[i][j] = Math.max(1, (int) (1.0 + (ln[i] * ln[j]) / d)); sink = r; });
        t("  MoveOrderer", () -> sink = new MoveOrderer());
        t("  QuietHistory", () -> sink = new QuietHistory());
        t("  move lists, 148 x 256 and pv", () -> { sink = new int[148][256]; sink = new int[148][148]; });
        t("Thread start and join", () -> { Thread q = new Thread(() -> { }); q.start(); try { q.join(); } catch (InterruptedException e) { } });
    }
}
