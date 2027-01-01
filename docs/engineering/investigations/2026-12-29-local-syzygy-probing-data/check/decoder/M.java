import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.File;
import java.nio.file.*;
import java.util.*;

/** Missing files and odd paths: an answer is FAILED or the full set's answer, never another value. */
public class M {
    static final int FAILED = SyzygyProbe.FAILED;

    public static void main(String[] args) throws Exception {
        String full = args[0];
        List<String> lines = Files.readAllLines(Paths.get(args[1]));
        Path work = Paths.get(args[2]);
        List<Board> boards = new ArrayList<>();
        List<String> fens = new ArrayList<>();
        for (int i = 0; i < lines.size(); i += 11) {
            String fen = lines.get(i).split("\\|")[0];
            Board b = new Board(fen);
            b.setSearchMode(true);
            boards.add(b);
            fens.add(fen);
        }
        int n = boards.size();
        int[] w = new int[n], d = new int[n];
        SyzygyProbe ref = new SyzygyProbe(SyzygyTables.open(full));
        for (int i = 0; i < n; i++) { w[i] = ref.wdl(boards.get(i)); d[i] = ref.dtz(boards.get(i)); }
        List<File> files = new ArrayList<>();
        for (String dir : full.split(":")) for (File f : new File(dir).listFiles()) files.add(f);
        Collections.sort(files);
        Random rng = new Random(5150);
        String[] modes = { "drop50", "drop50b", "drop10", "wdlOnly", "dtzOnly", "noMen4", "dirAsFile", "zeroLength", "empty" };
        for (String mode : modes) {
            Path dir = work.resolve(mode + " with space");
            Files.createDirectories(dir);
            Set<String> dropped = new HashSet<>();
            for (File f : files) {
                String name = f.getName();
                if (!dropped.add(name)) { }
                String mat = name.substring(0, name.indexOf('.'));
                boolean keep = switch (mode) {
                    case "drop50", "drop50b" -> rng.nextBoolean();
                    case "drop10" -> rng.nextInt(10) != 0;
                    case "wdlOnly" -> name.endsWith(".rtbw");
                    case "dtzOnly" -> name.endsWith(".rtbz");
                    case "noMen4" -> mat.length() != 5;
                    case "empty" -> false;
                    default -> true;
                };
                Path link = dir.resolve(name);
                Files.deleteIfExists(link);
                if (mode.equals("dirAsFile") && rng.nextInt(4) == 0) { Files.createDirectory(link); continue; }
                if (mode.equals("zeroLength") && rng.nextInt(4) == 0) { Files.createFile(link); continue; }
                if (keep) Files.createSymbolicLink(link, f.toPath().toAbsolutePath());
            }
            check(mode, dir.toString(), boards, w, d);
        }
        // odd path strings
        String a = full.split(":")[0], b = full.split(":")[1];
        String[] paths = { "", " ", ":", ":::", "/nonexistent", "/nonexistent:" + a, a + ":", ":" + a, a + "::" + b,
                a + ":" + a + ":" + b + ":" + b, a + "/:" + b + "/", " " + a + " : " + b, a + ":" + b + ":/dev/null",
                "/proc/self/mem", a + File.separator + "KQvK.rtbw", "\u0000", "~/x", "*" };
        for (String p : paths) check("path[" + p.replace("\u0000", "\\0") + "]", p, boards, w, d);
    }

    static void check(String label, String path, List<Board> boards, int[] w, int[] d) {
        try {
            SyzygyTables t = SyzygyTables.open(path);
            SyzygyProbe p = new SyzygyProbe(t);
            int wrong = 0, wf = 0, df = 0, wfull = 0;
            for (int i = 0; i < boards.size(); i++) {
                Board b = boards.get(i);
                int x = p.wdl(b), y = p.dtz(b);
                if (x == FAILED) wf++; else if (x != w[i]) wrong++;
                if (y == FAILED) df++; else if (y != d[i]) wrong++;
            }
            System.out.println(label + ": maxPieces=" + t.maxPieces() + " wdlFiles=" + t.wdlFiles() + " dtzFiles=" + t.dtzFiles()
                    + " n=" + boards.size() + " wdlFailed=" + wf + " dtzFailed=" + df + " WRONG=" + wrong);
        } catch (Throwable e) {
            System.out.println(label + ": ESCAPE " + e);
        }
    }
}
