import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;
import coeusyk.game.chess.core.syzygy.DTZResult;
import coeusyk.game.chess.core.syzygy.SyzygyProber;
import coeusyk.game.chess.core.syzygy.WDLResult;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Reproductions of the semantics of the Syzygy hooks, with a prober answered by python-chess. */
public class Repro {
    static final String PY = "@SHARED@/venv/bin/python";
    static final String ORACLE = "@WORK@/work/a-semantics/scripts/oracle.py";
    static final String TB = "@SHARED@/tb/men34";

    static final class PyProber implements SyzygyProber {
        final Process p;
        final BufferedWriter w;
        final BufferedReader r;
        final Map<String, String> cache = new HashMap<>();
        boolean dtz = true;       // false: WDL files only
        boolean interior = true;
        int wdlCalls;
        int maxClockProbed;

        PyProber() throws IOException {
            p = new ProcessBuilder(PY, "-I", ORACLE, TB, "stdio").redirectError(ProcessBuilder.Redirect.INHERIT).start();
            w = new BufferedWriter(new OutputStreamWriter(p.getOutputStream()));
            r = new BufferedReader(new InputStreamReader(p.getInputStream()));
        }

        synchronized String ask(String cmd, Board board) {
            // Neither python-chess probe reads the clock, so key on placement, side, castling and en passant only.
            String[] f = board.toFen().split(" ");
            String req = cmd + " " + f[0] + " " + f[1] + " " + f[2] + " " + f[3] + " 0 1";
            return cache.computeIfAbsent(req, k -> {
                try {
                    w.write(k + "\n");
                    w.flush();
                    return r.readLine();
                } catch (IOException e) {
                    throw new RuntimeException(e);
                }
            });
        }

        static WDLResult.WDL map(int wdl) {   // cursed win / blessed loss -> draw (50-move rule respected)
            return wdl == 2 ? WDLResult.WDL.WIN : wdl == -2 ? WDLResult.WDL.LOSS : WDLResult.WDL.DRAW;
        }

        @Override public WDLResult probeWDL(Board board) {
            wdlCalls++;
            maxClockProbed = Math.max(maxClockProbed, board.getHalfmoveClock());
            String a = ask("WDL", board);
            if (a.equals("INVALID")) return WDLResult.INVALID;
            return new WDLResult(map(Integer.parseInt(a)), true);
        }

        @Override public DTZResult probeDTZ(Board board) {
            if (!dtz) return DTZResult.INVALID;
            String a = ask("DTZ", board);
            if (a.equals("INVALID")) return DTZResult.INVALID;
            String[] f = a.split(" ");
            if (f[2].equals("-")) return DTZResult.INVALID;
            return new DTZResult(f[2], Integer.parseInt(f[1]), map(Integer.parseInt(f[0])), true);
        }

        @Override public boolean isAvailable() { return true; }
        @Override public boolean allowsInteriorProbing() { return interior; }
        @Override public int getPieceLimit() { return 4; }
    }

    static String uci(Move m) {
        if (m == null) return "0000";
        String s = sq(m.startSquare) + sq(m.targetSquare);
        if (m.reaction != null && m.reaction.startsWith("promote-")) s += m.reaction.substring(8);
        return s;
    }

    static String sq(int i) {
        return "" + (char) ('a' + i % 8) + (8 - i / 8);
    }

    static Move find(Board b, String u) {
        for (Move m : new MovesGenerator(b).getActiveMoves(b.getActiveColor())) {
            if (uci(m).equals(u)) return m;
        }
        throw new IllegalStateException("no move " + u + " in " + b.toFen());
    }

    static String pv(List<Move> line) {
        StringBuilder sb = new StringBuilder();
        for (Move m : line) sb.append(uci(m)).append(' ');
        return sb.toString().trim();
    }

    static SearchResult run(String label, String fen, int depth, PyProber prober) {
        Searcher s = new Searcher();
        if (prober != null) s.setSyzygyProber(prober);
        SearchResult r = s.searchDepth(new Board(fen), depth);
        System.out.printf("  %-28s depth=%d move=%s score=%d pv=[%s]%n", label, r.depthReached(),
                uci(r.bestMove()), r.scoreCp(), pv(r.principalVariation()));
        return r;
    }

    public static void main(String[] args) throws Exception {
        switch (args[0]) {
            case "one" -> {          // one <fen> <depth>: no prober, WDL+DTZ prober, WDL-only prober
                String fen = args[1];
                int d = Integer.parseInt(args[2]);
                System.out.println(fen);
                run("no prober", fen, d, null);
                PyProber full = new PyProber();
                run("prober with DTZ", fen, d, full);
                PyProber wdl = new PyProber();
                wdl.dtz = false;
                run("prober WDL only", fen, d, wdl);
                System.out.println("  WDL-only interior probes=" + wdl.wdlCalls + " max clock probed=" + wdl.maxClockProbed);
            }
            case "multipv" -> {      // multipv <fen> <depth> <lines>
                Searcher s = new Searcher();
                PyProber p = new PyProber();
                s.setSyzygyProber(p);
                s.setMultiPV(Integer.parseInt(args[3]));
                int depth = Integer.parseInt(args[2]);
                s.iterativeDeepening(new Board(args[1]), depth, () -> false, () -> false, info -> {
                    if (info.depth() == depth) {
                        System.out.printf("  multipv %d score %d pv %s%n", info.multipv(), info.scoreCp(), pv(info.pv()));
                    }
                });
                System.out.println("  max clock probed=" + p.maxClockProbed);
            }
            case "selfplay" -> {     // selfplay <fen> <depth> <mode: none|full|wdl> <maxplies>
                Board board = new Board(args[1]);
                int depth = Integer.parseInt(args[2]);
                String mode = args[3];
                int max = Integer.parseInt(args[4]);
                PyProber oracle = new PyProber();           // the defender, and the referee
                PyProber engineProber = mode.equals("none") ? null : new PyProber();
                if (engineProber != null) engineProber.dtz = mode.equals("full");
                TranspositionTable tt = new TranspositionTable(16);
                StringBuilder moves = new StringBuilder();
                String winner = board.getActiveColor() + "";
                String outcome = "ply cap";
                for (int ply = 0; ply < max; ply++) {
                    var legal = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
                    if (legal.isEmpty()) { outcome = board.isActiveColorInCheck() ? "MATE" : "stalemate"; break; }
                    if (board.isFiftyMoveRuleDraw()) { outcome = "DRAW by fifty-move rule"; break; }
                    if (board.isThreefoldRepetition()) { outcome = "DRAW by threefold repetition"; break; }
                    if (board.isInsufficientMaterial()) { outcome = "DRAW insufficient material"; break; }
                    Move m;
                    if ((board.getActiveColor() + "").equals(winner)) {
                        Searcher s = new Searcher();
                        s.setSharedTranspositionTable(tt);
                        if (engineProber != null) s.setSyzygyProber(engineProber);
                        SearchResult r = s.searchDepth(board, depth);
                        m = find(board, uci(r.bestMove()));
                        if (ply < 12 || ply % 20 == 0) {
                            System.out.printf("  ply %2d clock %2d engine plays %s score %d%n",
                                    ply, board.getHalfmoveClock(), uci(m), r.scoreCp());
                        }
                    } else {
                        m = find(board, oracle.ask("DTZ", board).split(" ")[2]);   // DTZ-optimal defence
                    }
                    moves.append(uci(m)).append(' ');
                    board.makeMove(m);
                }
                System.out.println("  result: " + outcome + " after " + moves.toString().trim().split(" ").length
                        + " plies, final " + board.toFen());
            }
            case "helpertt" -> {     // helpertt <fen> <depth>: a searcher without a prober fills the shared table first
                String fen = args[1];
                int depth = Integer.parseInt(args[2]);
                System.out.println(fen);
                PyProber p1 = new PyProber();
                p1.dtz = false;
                Searcher alone = new Searcher();
                alone.setSharedTranspositionTable(new TranspositionTable(16));
                alone.setSyzygyProber(p1);
                SearchResult a = alone.searchDepth(new Board(fen), depth);
                System.out.println("  main alone:              move=" + uci(a.bestMove()) + " score=" + a.scoreCp()
                        + " wdlProbes=" + p1.wdlCalls);
                TranspositionTable tt = new TranspositionTable(16);
                Searcher helper = new Searcher();            // as UciApplication builds helpers: no prober
                helper.setSharedTranspositionTable(tt);
                helper.searchDepth(new Board(fen), depth + 2);
                PyProber p2 = new PyProber();
                p2.dtz = false;
                Searcher main = new Searcher();
                main.setSharedTranspositionTable(tt);
                main.setSyzygyProber(p2);
                SearchResult b = main.searchDepth(new Board(fen), depth);
                System.out.println("  main after helper fills: move=" + uci(b.bestMove()) + " score=" + b.scoreCp()
                        + " wdlProbes=" + p2.wdlCalls);
            }
            default -> throw new IllegalArgumentException(args[0]);
        }
    }
}
