package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.SyzygyProber;
import coeusyk.game.chess.core.syzygy.WDLResult;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.List;

/**
 * The develop Searcher, driven as the UCI layer drives it for one go from an empty state, with an injected prober that answers
 * interior WDL probes for positions with at most LIMIT men from local tables (through probe_server.py). LIMIT 0 = no prober (control).
 * stdin lines: key TAB evaluator(classical|empyrean) TAB fen TAB moves TAB nodes
 * args: LIMIT NETWORK PYTHON SERVER
 */
public final class InteriorProbe {
    static final class Pipe implements SyzygyProber {
        final int limit; final BufferedWriter out; final BufferedReader in; final HashMap<String, WDLResult> cache = new HashMap<>(); long probes;
        Pipe(int limit, String python, String server) throws Exception {
            this.limit = limit;
            Process p = new ProcessBuilder(python, "-I", server).redirectError(ProcessBuilder.Redirect.INHERIT).start();
            out = new BufferedWriter(new OutputStreamWriter(p.getOutputStream()));
            in = new BufferedReader(new InputStreamReader(p.getInputStream()));
        }
        @Override public WDLResult probeWDL(Board board) {
            probes++;
            String[] f = board.toFen().split(" ");
            String key = f[0] + " " + f[1] + " " + f[2] + " " + f[3] + " 0 1";
            WDLResult r = cache.get(key);
            if (r != null) return r;
            try {
                out.write(key); out.write('\n'); out.flush();
                String a = in.readLine();
                r = switch (a) { case "W" -> WDLResult.win(); case "L" -> WDLResult.loss(); case "D" -> WDLResult.draw(); default -> WDLResult.INVALID; };
            } catch (Exception e) { throw new IllegalStateException(e); }
            cache.put(key, r);
            return r;
        }
        @Override public DTZResult probeDTZ(Board board) { return DTZResult.INVALID; }
        @Override public boolean isAvailable() { return true; }
        @Override public int getPieceLimit() { return limit; }
    }

    public static void main(String[] args) throws Exception {
        int limit = Integer.parseInt(args[0]);
        NnueNetwork net = NnueNetwork.load(Path.of(args[1]));
        Pipe pipe = limit > 0 ? new Pipe(limit, args[2], args[3]) : null;
        Method toUci = Class.forName("coeusyk.game.chess.uci.UciApplication").getDeclaredMethod("moveToUci", Move.class);
        toUci.setAccessible(true);
        TranspositionTable tt = new TranspositionTable(64);
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String line; (line = in.readLine()) != null; ) {
            String[] f = line.split("\t", -1);
            Board board = new Board(f[2]);
            for (String wanted : f[3].isEmpty() ? new String[0] : f[3].split(" ")) {
                Move found = null;
                for (Move m : new MovesGenerator(board).getActiveMoves(board.getActiveColor())) {
                    if (toUci.invoke(null, m).equals(wanted)) found = m;
                }
                board.makeMove(found);
            }
            board = board.snapshotForSearch().newBoard();
            tt.clear();
            tt.incrementGeneration();
            SearchNodeBudget budget = SearchNodeBudget.unshared(Long.parseLong(f[4]));
            Searcher s = new Searcher();
            s.setSharedTranspositionTable(tt);
            s.setQuietHistory(new QuietHistory());
            s.setPawnHashSizeMb(1);
            if (f[1].equals("empyrean")) s.setEvaluatorStrategy(new NnueEvaluator(net));
            s.setContempt(0);
            s.setNodeBudget(budget);
            if (pipe != null) { s.setSyzygyProber(pipe); s.setSyzygyProbeDepth(1); }
            long before = pipe == null ? 0 : pipe.probes;
            SearchResult r = s.iterativeDeepening(board, 127, budget::isExhausted, budget::isExhausted, i -> { });
            System.out.println("{\"key\":\"" + f[0] + "\",\"move\":\"" + (r.bestMove() == null ? "-" : toUci.invoke(null, r.bestMove()))
                    + "\",\"score\":" + r.scoreCp() + ",\"depth\":" + r.depthReached() + ",\"probes\":" + (pipe == null ? 0 : pipe.probes - before) + "}");
            System.out.flush();
        }
    }
}
