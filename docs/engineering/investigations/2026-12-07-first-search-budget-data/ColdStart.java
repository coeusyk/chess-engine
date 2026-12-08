import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * Time from "go" to "bestmove" for the first search of a fresh engine process at very short limits, where the JVM is
 * still cold and 1024 stop polls take longest. Jars alternate within each round and limit.
 *
 * Usage: java ColdStart.java rounds a.jar b.jar ["go limit" ...]
 * Output (TSV): round limit jar elapsed_ms depth bestmove
 * Depth 0 means no iteration finished: the soft limit passed during setup and the engine sent its first legal move.
 */
public class ColdStart {
    private static String[] LIMITS = {"movetime 1", "wtime 100 btime 100", "wtime 1000 btime 1000"};

    public static void main(String[] args) throws Exception {
        int rounds = Integer.parseInt(args[0]);
        String[] jars = {args[1], args[2]};
        if (args.length > 3) LIMITS = Arrays.copyOfRange(args, 3, args.length);
        List<String> fens = Files.readAllLines(Path.of("corpus.txt")).stream().map(String::trim)
                .filter(s -> !s.isEmpty()).toList();
        System.out.println("round\tlimit\tjar\telapsed_ms\tdepth\tbestmove");
        List<List<Double>> times = new ArrayList<>();
        for (int i = 0; i < LIMITS.length * jars.length; i++) times.add(new ArrayList<>());
        for (int round = 0; round < rounds; round++) {
            String fen = fens.get(round % fens.size());
            for (int l = 0; l < LIMITS.length; l++) {
                for (int k = 0; k < jars.length; k++) {
                    int j = (round + k) % jars.length;
                    times.get(l * jars.length + j).add(run(jars[j], fen, LIMITS[l], round));
                }
            }
        }
        for (int l = 0; l < LIMITS.length; l++) {
            for (int j = 0; j < jars.length; j++) {
                double[] s = times.get(l * jars.length + j).stream().mapToDouble(Double::doubleValue).sorted().toArray();
                System.out.printf("SUMMARY\t%s\t%s\tn=%d median=%.1f p90=%.1f max=%.1f%n", LIMITS[l], jars[j], s.length,
                        s[s.length / 2], s[(int) (s.length * 0.9)], s[s.length - 1]);
            }
        }
    }

    private static double run(String jar, String fen, String limit, int round) throws Exception {
        Process process = new ProcessBuilder("java", "--add-modules", "jdk.incubator.vector", "-jar", jar)
                .redirectError(ProcessBuilder.Redirect.DISCARD).start();
        try (PrintStream in = new PrintStream(process.getOutputStream(), true);
             BufferedReader out = new BufferedReader(new InputStreamReader(process.getInputStream()))) {
            in.println("uci");
            await(out, "uciok");
            in.println("isready");
            await(out, "readyok");
            in.println("position fen " + fen);
            long start = System.nanoTime();
            in.println("go " + limit);
            String depth = "0";
            String line;
            while ((line = out.readLine()) != null && !line.startsWith("bestmove")) {
                List<String> tokens = Arrays.asList(line.split(" "));
                int at = tokens.indexOf("depth");
                if (at >= 0 && at + 1 < tokens.size()) depth = tokens.get(at + 1);
            }
            double ms = (System.nanoTime() - start) / 1e6;
            if (line == null) throw new AssertionError("no bestmove from " + jar);
            System.out.printf("%d\t%s\t%s\t%.1f\t%s\t%s%n", round, limit, jar, ms, depth, line.split(" ")[1]);
            in.println("quit");
            return ms;
        } finally {
            process.waitFor();
        }
    }

    private static void await(BufferedReader out, String token) throws Exception {
        String line;
        while ((line = out.readLine()) != null) {
            if (line.equals(token)) return;
        }
        throw new AssertionError("engine ended before " + token);
    }
}
