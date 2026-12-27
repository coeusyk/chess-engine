package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.eval.ClassicalEvaluator;
import coeusyk.game.chess.core.eval.EvaluatorStrategy;
import coeusyk.game.chess.core.eval.nnue.NnueEvaluator;
import coeusyk.game.chess.core.eval.nnue.NnueNetwork;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.function.Supplier;

/**
 * Lab only, never merged.
 * tree EVAL FENS DEPTH OUT.jsonl SAMPLES|- K : one fresh searcher per position, fixed depth, counters per position.
 * verify EVAL SAMPLES OUT.tsv : redo every sampled decision in a fresh searcher.
 * consist NETWORK SAMPLES OUT.tsv LIMIT : parent against child static values and static against depth 6, both evaluators.
 */
public final class LabMain {

    private LabMain() {
    }

    public static void main(String[] args) throws Exception {
        NnueNetwork net = args[1].equals("classical") ? null
                : NnueNetwork.load(Files.readAllBytes(Path.of(args[1])));
        Supplier<EvaluatorStrategy> evaluator =
                () -> net == null ? new ClassicalEvaluator() : new NnueEvaluator(net);
        switch (args[0]) {
            case "tree" -> tree(args, evaluator);
            case "verify" -> verify(args, evaluator);
            case "consist" -> consist(args, evaluator);
            case "mates" -> mates(args, evaluator);
            case "judge" -> judge(args, evaluator);
            default -> throw new IllegalArgumentException(args[0]);
        }
    }

    private static Searcher searcher(Supplier<EvaluatorStrategy> evaluator, int hashMb) {
        Searcher s = new Searcher();
        s.setTranspositionTableSizeMb(hashMb);
        s.setEvaluatorStrategy(evaluator.get());
        return s;
    }

    private static void tree(String[] args, Supplier<EvaluatorStrategy> evaluator) throws Exception {
        List<String> fens = Files.readAllLines(Path.of(args[2])).stream().filter(l -> !l.isBlank()).toList();
        int depth = Integer.parseInt(args[3]);
        boolean sample = !args[5].equals("-");
        try (PrintWriter out = new PrintWriter(args[4]);
             PrintWriter samples = sample ? new PrintWriter(args[5]) : null) {
            for (int i = 0; i < fens.size(); i++) {
                Board board = new Board(fens.get(i).trim());
                Searcher s = searcher(evaluator, 16);
                if (sample) {
                    s.labSampler = new LabSampler(Integer.parseInt(args[6]), 8, 1000 + i);
                }
                SearchResult r = s.searchDepth(board, depth);
                NodeAccounting a = s.nodeAccounting(r);
                StringBuilder byDepth = new StringBuilder();
                for (int d = 1; d <= depth; d++) {
                    byDepth.append(d > 1 ? "," : "").append(s.labCalls[d]);
                }
                out.println("{\"i\":" + i
                        + ",\"best\":" + (r.bestMove() == null ? 0 : r.bestMove().pack())
                        + ",\"score\":" + r.scoreCp()
                        + ",\"calls\":" + (a.abEntries() + a.quiescenceNodes())
                        + ",\"ab\":" + a.abEntries()
                        + ",\"q\":" + a.quiescenceNodes()
                        + ",\"rep\":" + a.nodesVisited()
                        + ",\"made\":" + a.allSearchMakes()
                        + ",\"bc\":" + r.betaCutoffs()
                        + ",\"fmc\":" + r.firstMoveCutoffs()
                        + ",\"lmr\":" + r.lmrApplications()
                        + ",\"lmrr\":" + s.labLmrResearch
                        + ",\"pvsr\":" + s.labPvsResearch
                        + ",\"asp\":" + (s.timeStats().aspirationFailLows + s.timeStats().aspirationFailHighs)
                        + ",\"rfp\":" + a.rfpCuts()
                        + ",\"nmp\":" + a.nullCuts()
                        + ",\"nmm\":" + a.nullMakes()
                        + ",\"tt\":" + a.ttCuts()
                        + ",\"hz\":" + s.labHorizonPly
                        + ",\"hzn\":" + a.horizonToQ()
                        + ",\"cd\":[" + byDepth + "]}");
                if (sample) {
                    for (String line : s.labSampler.lines(i)) {
                        samples.println(line);
                    }
                }
            }
        }
    }

    private static void verify(String[] args, Supplier<EvaluatorStrategy> evaluator) throws Exception {
        SearchSwitches fullWidth = SearchSwitches.withOff(SearchSwitches.Feature.NMP, SearchSwitches.Feature.RFP,
                SearchSwitches.Feature.RAZORING, SearchSwitches.Feature.FUTILITY, SearchSwitches.Feature.LMP,
                SearchSwitches.Feature.LMR, SearchSwitches.Feature.SEE_PRUNE);
        try (PrintWriter out = new PrintWriter(args[3])) {
            for (String line : Files.readAllLines(Path.of(args[2]))) {
                String[] f = line.split("\t");
                LabSampler.Sample sample = LabSampler.parse(f);
                int score = searcher(evaluator, 1).labVerify(new Board(sample.fen()), sample);
                String full = "na";
                if (sample.depth() <= 5) {
                    Searcher w = new Searcher(true, true, true, true, true, true, fullWidth);
                    w.setTranspositionTableSizeMb(1);
                    w.setEvaluatorStrategy(evaluator.get());
                    full = Integer.toString(w.labVerify(new Board(sample.fen()), sample));
                }
                out.println(f[0] + "\t" + LabSampler.NAMES[sample.rule()] + "\t" + sample.depth() + "\t"
                        + sample.alpha() + "\t" + sample.beta() + "\t" + sample.eval() + "\t" + sample.weight() + "\t"
                        + score + "\t" + full);
            }
        }
    }

    /** mates EVAL TSV CALLS OUT.tsv : one fresh searcher per known mate at a fixed number of search calls. */
    private static void mates(String[] args, Supplier<EvaluatorStrategy> evaluator) throws Exception {
        List<String> rows = Files.readAllLines(Path.of(args[2])).stream().filter(l -> !l.isBlank()).toList();
        long calls = Long.parseLong(args[3]);
        try (PrintWriter out = new PrintWriter(args[4])) {
            for (int i = 0; i < rows.size(); i++) {
                String[] f = rows.get(i).split("\t");
                int moves = Integer.parseInt(f[1]);
                SearchResult r = searcher(evaluator, 16).searchNodes(new Board(f[0]), calls);
                int within = r.scoreCp() >= Searcher.MATE_SCORE - (2 * moves - 1) ? 1 : 0;
                int any = r.scoreCp() >= Searcher.MATE_SCORE - Searcher.MAX_PLY ? 1 : 0;
                out.println(i + "\t" + moves + "\t" + within + "\t" + any + "\t" + r.depthReached());
            }
        }
    }

    /** judge EVAL SAMPLES OUT.tsv : every sampled decision of depth 5 or less, judged four plies deeper. */
    private static void judge(String[] args, Supplier<EvaluatorStrategy> evaluator) throws Exception {
        try (PrintWriter out = new PrintWriter(args[3])) {
            for (String line : Files.readAllLines(Path.of(args[2]))) {
                String[] f = line.split("\t");
                LabSampler.Sample sample = LabSampler.parse(f);
                if (sample.depth() > 5) {
                    continue;
                }
                Searcher s = searcher(evaluator, 4);
                s.labJudge = true;
                int score = s.labVerify(new Board(sample.fen()), LabSampler.deeper(sample, 4));
                out.println(f[0] + "\t" + LabSampler.NAMES[sample.rule()] + "\t" + sample.depth() + "\t"
                        + sample.alpha() + "\t" + sample.beta() + "\t" + sample.eval() + "\t" + sample.weight() + "\t"
                        + score + "\tna");
            }
        }
    }

    private static int staticValue(EvaluatorStrategy e, Board board) {
        e.reset(board);
        return e.evaluate(board);
    }

    private static void consist(String[] args, Supplier<EvaluatorStrategy> network) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[2]));
        int limit = Integer.parseInt(args[4]);
        int step = Math.max(1, lines.size() / limit);
        EvaluatorStrategy[] both = {new ClassicalEvaluator(), network.get()};
        String[] names = {"classical", "nnue"};
        int[] moves = new int[256];
        try (PrintWriter out = new PrintWriter(args[3])) {
            int used = 0;
            for (int n = 0; n < lines.size() && used < limit; n += step) {
                String[] f = lines.get(n).split("\t");
                Board board = new Board(f[13]);
                if (board.isActiveColorInCheck()) {
                    continue;
                }
                used++;
                int count = MovesGenerator.generate(board, moves);
                int pieces = Long.bitCount(board.getAllOccupancy());
                for (int e = 0; e < 2; e++) {
                    int parent = staticValue(both[e], board);
                    int taken = 0;
                    for (int m = n % 5; m < count && taken < 4; m += 5) {
                        if (Move.isPromotion(moves[m])) {
                            continue;
                        }
                        board.makeMove(moves[m]);
                        if (Long.bitCount(board.getAllOccupancy()) == pieces && !board.isActiveColorInCheck()) {
                            taken++;
                            out.println("pair\t" + f[0] + "\t" + names[e] + "\t" + parent + "\t"
                                    + staticValue(both[e], board));
                        }
                        board.unmakeMove();
                    }
                    if (used % 4 == 0) {
                        int which = e;
                        Searcher s = searcher(() -> which == 0 ? new ClassicalEvaluator() : network.get(), 4);
                        SearchResult r = s.searchDepth(new Board(f[13]), 6);
                        if (Math.abs(r.scoreCp()) < 2000) {
                            out.println("deep\t" + f[0] + "\t" + names[e] + "\t" + parent + "\t" + r.scoreCp());
                        }
                    }
                }
            }
        }
    }
}
