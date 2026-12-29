import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.File;
import java.io.IOException;
import java.nio.file.*;
import java.util.*;

/** Damaged files: nothing may escape the class, nothing may hang. args: srcDirs workDir posFile seed mat... */
public class F {
    static final int FAILED = SyzygyProbe.FAILED;
    static volatile long started;
    static volatile String doing = "";
    static int escapes, hangs, outOfRange;

    public static void main(String[] args) throws Exception {
        String[] src = args[0].split(":");
        Path work = Paths.get(args[1]);
        Random rng = new Random(Long.parseLong(args[3]));
        Thread watchdog = new Thread(() -> {
            while (true) {
                long s = started;
                if (s != 0 && System.nanoTime() - s > 20_000_000_000L) {
                    System.out.println("HANG " + doing);
                    Runtime.getRuntime().halt(3);
                }
                try { Thread.sleep(500); } catch (InterruptedException e) { return; }
            }
        });
        watchdog.setDaemon(true);
        watchdog.start();
        List<String> all = Files.readAllLines(Paths.get(args[2]));
        for (int m = 4; m < args.length; m++) {
            String mat = args[m];
            List<Board> boards = new ArrayList<>();
            for (String line : all) {
                String[] p = line.split("\\|");
                if (p[2].equals(mat) && boards.size() < 250) {
                    Board b = new Board(p[0]);
                    b.setSearchMode(true);
                    boards.add(b);
                }
            }
            SyzygyTables intact = SyzygyTables.open(args[0]);
            SyzygyProbe good = new SyzygyProbe(intact);
            int[] w0 = new int[boards.size()], d0 = new int[boards.size()];
            for (int i = 0; i < boards.size(); i++) {
                w0[i] = good.wdl(boards.get(i));
                d0[i] = good.dtz(boards.get(i));
            }
            for (String ext : new String[] { ".rtbw", ".rtbz" }) {
                File orig = null;
                for (String d : src) {
                    File f = new File(d, mat + ext);
                    if (f.isFile()) { orig = f; break; }
                }
                byte[] bytes = Files.readAllBytes(orig.toPath());
                Path dir = work.resolve(mat + ext);
                Files.createDirectories(dir);
                int[] stat = new int[4]; // mutants, probes, failed, different
                // truncations
                TreeSet<Integer> lengths = new TreeSet<>();
                for (int len = 0; len <= Math.min(bytes.length, 400); len++) lengths.add(len);
                for (int len = 16; len < bytes.length; len += 64 * Math.max(1, bytes.length / 64 / 300)) lengths.add(len);
                for (int k = 1; k <= 8; k++) if (bytes.length - 64 * k > 0) lengths.add(bytes.length - 64 * k);
                for (int k = 0; k < 40; k++) lengths.add(16 + 64 * rng.nextInt(bytes.length / 64 + 1));
                int truncatedServed = 0;
                for (int len : lengths) {
                    if (len >= bytes.length) continue;
                    int[] before = stat.clone();
                    run(args[0], dir, mat, ext, Arrays.copyOf(bytes, len), boards, w0, d0, stat, "trunc " + len);
                    if (stat[3] != before[3]) truncatedServed++;
                }
                int truncDifferent = stat[3];
                // single bytes of the header, then random bytes anywhere
                int header = Math.min(bytes.length, 160);
                for (int at = 0; at < header; at++) {
                    for (int v : new int[] { 0x00, 0xFF, bytes[at] ^ 1, bytes[at] ^ 0x10, bytes[at] ^ 0x80, rng.nextInt(256) }) {
                        if ((byte) v == bytes[at]) continue;
                        byte[] c = bytes.clone();
                        c[at] = (byte) v;
                        run(args[0], dir, mat, ext, c, boards, w0, d0, stat, "header " + at + "=" + (v & 255));
                    }
                }
                for (int k = 0; k < 600; k++) {
                    byte[] c = bytes.clone();
                    int flips = 1 + rng.nextInt(k % 3 == 0 ? 2000 : 8);
                    for (int f = 0; f < flips; f++) c[5 + rng.nextInt(c.length - 5)] = (byte) rng.nextInt(256);
                    run(args[0], dir, mat, ext, c, boards, w0, d0, stat, "random " + k);
                }
                for (int k = 0; k < 100; k++) { // noise behind a sound magic number
                    byte[] c = new byte[bytes.length];
                    rng.nextBytes(c);
                    System.arraycopy(bytes, 0, c, 0, 4 + (k % 4));
                    run(args[0], dir, mat, ext, c, boards, w0, d0, stat, "noise " + k);
                }
                System.out.println(mat + ext + " size=" + bytes.length + " mutants=" + stat[0] + " probes=" + stat[1]
                        + " failed=" + stat[2] + " differing=" + stat[3] + " (by truncation " + truncDifferent + ") truncatedLengthsWithOtherValues=" + truncatedServed);
                System.gc();
            }
        }
        System.out.println("escapes=" + escapes + " hangs=" + hangs + " outOfRange=" + outOfRange);
    }

    static int gcCount;

    static void run(String srcPath, Path dir, String mat, String ext, byte[] content, List<Board> boards, int[] w0, int[] d0,
                    int[] stat, String what) throws IOException {
        Path file = dir.resolve(mat + ext);
        Files.deleteIfExists(file);
        Files.write(file, content);
        doing = mat + ext + " " + what;
        started = System.nanoTime();
        try {
            // the damaged folder comes first, every other table from the sources
            SyzygyProbe probe = new SyzygyProbe(SyzygyTables.open(dir + ":" + srcPath));
            stat[0]++;
            boolean shadowed = (content.length & 63) == 16;
            for (int i = 0; i < boards.size(); i++) {
                Board b = boards.get(i);
                long hash = b.getZobristHash(), occ = b.getAllOccupancy();
                int w = probe.wdl(b);
                int d = probe.dtz(b);
                if (b.getZobristHash() != hash || b.getAllOccupancy() != occ) { outOfRange++; System.out.println("BOARD CHANGED " + doing); }
                stat[1] += 2;
                if (w == FAILED) stat[2]++;
                if (d == FAILED) stat[2]++;
                if (w != FAILED && (w < -2 || w > 2)) { if (outOfRange++ < 5) System.out.println("RANGE wdl " + w + " " + doing); }
                if (d != FAILED && Math.abs((long) d) > 200000) { if (outOfRange++ < 5) System.out.println("RANGE dtz " + d + " " + doing); }
                if (shadowed && ((w != FAILED && w != w0[i]) || (d != FAILED && d != d0[i]))) stat[3]++;
                if (!shadowed && (w != w0[i] || d != d0[i])) { stat[3]++; }
            }
        } catch (Throwable t) {
            if (escapes++ < 10) {
                System.out.println("ESCAPE " + doing + " : " + t);
                t.printStackTrace(System.out);
            }
        } finally {
            started = 0;
        }
        if (++gcCount % 500 == 0) System.gc();
    }
}
