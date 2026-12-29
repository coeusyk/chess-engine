package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;

import java.nio.file.Path;
import java.util.*;

/** Requires the instrumented classes: every mutation a cut search makes must be a prefix of the uncut search's. */
public class PrefixHarness {
    public static void main(String[] args) throws Exception {
        CutHarness.NET = NnueNetwork.load(Path.of("@WORK@/wt/c3/networks/empyrean-1/empyrean-1.nnue"));
        boolean nnue = args[0].equals("nnue");
        String mode = args[1];
        int refN = Integer.parseInt(args[2]);     // node budget (or polls) of the reference run
        int dense = Integer.parseInt(args[3]);
        int stride = Integer.parseInt(args[4]);
        String only = args.length > 5 ? args[5] : "";
        long cuts = 0, events = 0;
        int failures = 0;
        for (CutHarness.Pos p : CutHarness.POSITIONS) {
            if (!only.isEmpty() && !only.contains("," + p.name() + ",")) continue;
            Board board = CutHarness.build(p);
            // optionally warm the histories and table with a first search, identically for every run
            Trace.on = false;
            Trace.size = 0;
            Searcher ref = CutHarness.newSearcher(nnue, p, null);
            CutHarness.applySearchMoves(ref, p, board);
            Trace.on = true;
            List<IterationInfo> refInfos = new ArrayList<>();
            CutHarness.run(ref, board, mode, refN, refInfos);
            Trace.on = false;
            long[] reference = Arrays.copyOf(Trace.buf, Trace.size);
            long posCuts = 0, maxLen = 0;
            for (long n = 1; n < refN; n += (n < dense ? 1 : stride)) {
                Searcher s = CutHarness.newSearcher(nnue, p, null);
                CutHarness.applySearchMoves(s, p, board);
                Trace.size = 0;
                Trace.on = true;
                List<IterationInfo> infos = new ArrayList<>();
                CutHarness.run(s, board, mode, n, infos);
                Trace.on = false;
                posCuts++;
                maxLen = Math.max(maxLen, Trace.size);
                events += Trace.size;
                boolean ok = Trace.size <= reference.length
                        && Arrays.equals(Trace.buf, 0, Trace.size, reference, 0, Trace.size);
                if (!ok) {
                    failures++;
                    if (failures < 20) {
                        int at = Arrays.mismatch(Trace.buf, 0, Trace.size, reference, 0, Math.min(Trace.size, reference.length));
                        System.out.println("FAIL not a prefix: " + p.name() + " " + mode + " n=" + n
                                + " size=" + Trace.size + " ref=" + reference.length + " first mismatch " + at);
                    }
                }
                // completed iterations must be the reference's completed iterations
                List<IterationInfo> done = infos.stream().filter(IterationInfo::completed).toList();
                List<IterationInfo> rdone = refInfos.stream().filter(IterationInfo::completed).toList();
                for (int i = 0; i < done.size(); i++) {
                    IterationInfo a = done.get(i), b = i < rdone.size() ? rdone.get(i) : null;
                    if (b == null || a.depth() != b.depth() || a.scoreCp() != b.scoreCp() || a.multipv() != b.multipv()
                            || !a.pv().stream().map(CutHarness::uci).toList().equals(b.pv().stream().map(CutHarness::uci).toList())) {
                        failures++;
                        if (failures < 20) System.out.println("FAIL completed iteration differs: " + p.name() + " n=" + n + " i=" + i);
                        break;
                    }
                }
            }
            cuts += posCuts;
            System.out.printf("pos %-14s cuts=%d refEvents=%d maxCutEvents=%d failures=%d%n", p.name(), posCuts, reference.length, maxLen, failures);
        }
        System.out.printf("TOTAL eval=%s mode=%s cuts=%d eventsCompared=%d failures=%d kinds(store,corr,killer,cont,penalize,reward)=%s%n",
                args[0], mode, cuts, events, failures, Arrays.toString(Arrays.copyOfRange(Trace.kinds, 1, 7)));
        System.out.println("abort sites (singular,razor,null,moveloop,verify,lmr,singularExt)=" + Arrays.toString(Arrays.copyOfRange(Trace.kinds, 8, 15)));
    }
}
