import java.io.*; import java.nio.charset.StandardCharsets; import java.util.*;
/** Cold start of the UCI jar: milliseconds from process start to readyok and to the first bestmove, and of the table load alone. Usage: java Startup.java ROUNDS NAME=JAR ... */
public class Startup {
    public static void main(String[] a) throws Exception {
        int rounds = Integer.parseInt(a[0]); Map<String, List<Double>> out = new TreeMap<>();
        for (int r = 0; r < rounds; r++) for (int k = 1; k < a.length; k++) {
            String[] v = a[1 + (k - 1 + r) % (a.length - 1)].split("=", 2);
            for (String search : new String[] {"position startpos|go depth 1", "position fen 8/8/5k2/8/2P5/4K3/8/8 w - - 0 1|go depth 10"}) {
                long t = System.nanoTime();
                Process p = new ProcessBuilder("java", "--add-modules", "jdk.incubator.vector", "-jar", v[1]).redirectError(ProcessBuilder.Redirect.DISCARD).start();
                var in = new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8)); var w = new PrintWriter(p.getOutputStream(), true);
                w.println("uci"); w.println("isready"); while (!in.readLine().startsWith("readyok")) { }
                double ready = (System.nanoTime() - t) / 1e6; long g = System.nanoTime();
                for (String c : search.split("\\|")) w.println(c);
                while (!in.readLine().startsWith("bestmove")) { }
                double first = (System.nanoTime() - g) / 1e6; w.println("quit"); p.waitFor();
                String name = search.contains("startpos") ? "start position depth 1" : "pawn ending depth 10";
                out.computeIfAbsent("process start to readyok, " + v[0], x -> new ArrayList<>()).add(ready);
                out.computeIfAbsent("first go to bestmove, " + name + ", " + v[0], x -> new ArrayList<>()).add(first);
            }
        }
        for (var e : out.entrySet()) { var l = e.getValue(); Collections.sort(l); System.out.printf(Locale.ROOT, "%-62s median %7.1f ms  min %7.1f  max %7.1f  n %d%n", e.getKey(), l.get(l.size() / 2), l.get(0), l.get(l.size() - 1), l.size()); }
    }
}
