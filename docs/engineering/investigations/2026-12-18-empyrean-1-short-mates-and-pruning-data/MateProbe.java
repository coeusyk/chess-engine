import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.search.IterationInfo;
import coeusyk.game.chess.core.search.NodeAccounting;
import coeusyk.game.chess.core.search.SearchNodeBudget;
import coeusyk.game.chess.core.search.SearchResult;
import coeusyk.game.chess.core.search.Searcher;
import coeusyk.game.chess.core.search.TranspositionTable;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Collectors;

/**
 * A node-limited search set up as the UCI layer sets it up for one thread after ucinewgame (a fresh Searcher, a table
 * of the given size, contempt 0, pawn hash 1 MB, an empty quiet history, no time manager), with every iteration and
 * the engine's own node accounting printed. It changes nothing in the search. Run with -Dvex.nodeAccounting=true.
 *
 * Usage: java -Dvex.nodeAccounting=true --add-modules jdk.incubator.vector -cp ENGINE.jar MateProbe.java
 *        NETWORK.nnue|classical TABLE_MB NODES FENS.tsv   (FENS.tsv: one "id<TAB>fen" per line)
 *
 * With the instrumented build of instrumentation.diff, -Ddiag.trace.roots=true -Ddiag.trace.iters=4,5
 * -Ddiag.trace.root=a7a8q -Ddiag.trace.maxPly=5 also writes the trace lines to stderr.
 */
public class MateProbe {
    public static void main(String[] args) throws Exception {
        if (!Boolean.getBoolean("vex.nodeAccounting")) throw new IllegalStateException("set -Dvex.nodeAccounting=true");
        NnueNetwork network = "classical".equals(args[0]) ? null : NnueNetwork.load(Path.of(args[0]));
        int tableMb = Integer.parseInt(args[1]);
        long nodes = Long.parseLong(args[2]);
        for (String line : Files.readAllLines(Path.of(args[3]))) {
            if (line.isBlank()) continue;
            String[] f = line.split("\t");
            Searcher s = new Searcher();
            s.setSharedTranspositionTable(new TranspositionTable(tableMb));
            s.setPawnHashSizeMb(1);
            s.setContempt(0);
            if (network != null) s.setEvaluatorStrategy(new NnueEvaluator(network, false));
            SearchNodeBudget budget = SearchNodeBudget.unshared(nodes);
            s.setNodeBudget(budget);
            String id = f[0];
            SearchResult r = s.iterativeDeepening(new Board(f[1]), 127, budget::isExhausted, budget::isExhausted,
                    (IterationInfo i) -> System.out.printf("%s iter depth %d sel %d score %d nodes %d completed %b pv %s%n", id,
                            i.depth(), i.seldepth(), i.scoreCp(), i.nodes(), i.completed(),
                            i.pv().stream().limit(6).map(MateProbe::uci).collect(Collectors.joining(" "))));
            NodeAccounting a = s.nodeAccounting(r);
            System.out.printf("%s result best %s score %d depth %d main %d quiescence %d abEntries %d horizonToQ %d qMakes %d"
                            + " ttCuts %d rfpCuts %d nullMakes %d nullCuts %d razorQ %d razorReturns %d abortReturns %d"
                            + " drawOrBoundary %d reSearches %d rootReSearches %d deltaSkips %d futilitySkips %d lmr %d%n",
                    id, r.bestMove() == null ? "-" : uci(r.bestMove()), r.scoreCp(), r.depthReached(), a.nodesVisited(), a.quiescenceNodes(), a.abEntries(),
                    a.horizonToQ(), a.qMakes(), a.ttCuts(), a.rfpCuts(), a.nullMakes(), a.nullCuts(), a.razorQCalls(),
                    a.razorReturns(), a.abortReturns(), a.drawOrBoundary(), a.reSearches(), a.rootReSearches(),
                    r.deltaPruningSkips(), r.futilitySkips(), r.lmrApplications());
        }
    }

    /** As UciApplication.moveToUci. Square 0 is a8. */
    static String uci(Move m) {
        String s = sq(m.startSquare) + sq(m.targetSquare);
        return m.reaction != null && m.reaction.startsWith("promote-") ? s + m.reaction.charAt(8) : s;
    }

    static String sq(int square) {
        return "" + (char) ('a' + square % 8) + (8 - square / 8);
    }
}
