package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.eval.MopUp;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Probe for the residual between the tuner's integer evaluator and the production evaluator on moved parameters (#411).
 * Compile it against the module classes and run it on the same class path (it sits in the tuner package for package-private
 * access, so it has to share the tuner's class loader and cannot be started as a single-file source):
 *
 *   javac -cp engine-core/target/classes:engine-tuner/target/classes:slf4j and logback jars -d probe-classes ResidualProbe.java
 *   java -cp probe-classes:engine-core/target/classes:engine-tuner/target/classes:slf4j and logback jars
 *        coeusyk.game.chess.tuner.ResidualProbe train.epd train.provenance.jsonl scratch-dir K candidate1.txt [candidate2.txt ...]
 *
 * It carves the same selection set as the tuner run (seed 411, 10 percent), and for each candidate reports, per position,
 * the production score, the tuner score as the tuner computes it (mop-up read from the live production material, which is
 * the production material), and the tuner score computed while the candidate is loaded in production (so the mop-up
 * material threshold sees the candidate's material). Then it repeats the comparison with one parameter group at a time
 * moved from production to the candidate.
 */
public final class ResidualProbe {

    private static final String[] PIECES = {"Pawn", "Knight", "Bishop", "Rook", "Queen", "King"};

    /**
     * Mode "parity" (first argument): parity corpus.epd sampleSize seed. Compares the production evaluator with the
     * tuner's integer evaluator at the production parameters on a seeded random sample, with the mop-up positions included,
     * through the tuner's own SelectionProtocol.parity, and prints the two MSEs at a K calibrated on the sample.
     */
    private static void parityMode(String[] a) throws Exception {
        List<LabelledPosition> all = new ArrayList<>(PositionLoader.loadEpd(Path.of(a[1]), Integer.MAX_VALUE));
        java.util.Collections.shuffle(all, new java.util.Random(Long.parseLong(a[3])));
        List<LabelledPosition> sample = all.subList(0, Math.min(Integer.parseInt(a[2]), all.size()));
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        SelectionProtocol.Parity parity = SelectionProtocol.parity(sample, production, 3);
        int mopUp = 0;
        for (LabelledPosition lp : sample) {
            Board b = new Board(lp.pos().fen());
            int phase = Math.min(24, Long.bitCount(b.getWhiteKnights() | b.getBlackKnights()) + Long.bitCount(b.getWhiteBishops() | b.getBlackBishops())
                    + 2 * Long.bitCount(b.getWhiteRooks() | b.getBlackRooks()) + 4 * Long.bitCount(b.getWhiteQueens() | b.getBlackQueens()));
            if (MopUp.evaluate(b, phase) != 0) mopUp++;
        }
        double k = KFinder.findK(sample, production);
        double stat = TunerEvaluator.computeStaticMse(sample, production, k);
        double prod = TunerMain.computeProductionEvaluatorMse(sample, k);
        System.out.printf(java.util.Locale.ROOT,
                "corpus_positions_parsed=%d sample=%d seed=%s mop_up_active=%d (%.2f%%) compared=%d differing=%d max_abs_difference_cp=%d k=%.6f"
                        + " static_mse=%.10f production_mse=%.10f production_minus_static=%.3e%n",
                all.size(), sample.size(), a[3], mopUp, 100.0 * mopUp / sample.size(), parity.compared(), parity.differing(),
                parity.maxAbsDifference(), k, stat, prod, prod - stat);
        for (SelectionProtocol.Difference d : parity.first()) System.out.println("   first difference: production " + d.production() + " tuner " + d.tuner() + " " + d.fen());
    }

    public static void main(String[] a) throws Exception {
        if (a[0].equals("parity")) {
            parityMode(a);
            return;
        }
        Path scratch = Path.of(a[2]);
        Files.createDirectories(scratch);
        double k = Double.parseDouble(a[3]);
        List<LabelledPosition> all = PositionLoader.loadEpd(Path.of(a[0]), 2_000_000);
        SelectionProtocol.Carve carve = SelectionProtocol.carve(all, SelectionProtocol.loadProvenance(Path.of(a[1])), 411, 10);
        List<LabelledPosition> sel = carve.selection();
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        System.out.println("selection_positions=" + sel.size() + " k=" + k);
        for (int c = 4; c < a.length; c++) {
            double[] cand = parse(Path.of(a[c]), production);
            System.out.println("== candidate " + Path.of(a[c]).getFileName());
            report("all parameters", sel, cand, k, scratch, true);
            for (String[] g : groups()) {
                double[] mixed = production.clone();
                for (int i = Integer.parseInt(g[1]); i <= Integer.parseInt(g[2]); i++) mixed[i] = cand[i];
                report("group " + g[0] + " only", sel, mixed, k, scratch, false);
            }
        }
    }

    /** name, first index, last index. The tuner's parameter layout. */
    private static List<String[]> groups() {
        List<String[]> g = new ArrayList<>();
        g.add(new String[]{"material", "0", "11"});
        g.add(new String[]{"pst", "12", "779"});
        g.add(new String[]{"passed", "780", "791"});
        g.add(new String[]{"isolated_doubled", "792", "795"});
        g.add(new String[]{"king_safety", "796", "803"});
        g.add(new String[]{"mobility", "804", "811"});
        g.add(new String[]{"tempo", "812", "812"});
        g.add(new String[]{"evalconfig_terms", "813", "828"});
        g.add(new String[]{"hanging_scale_pieceattack", "829", "831"});
        return g;
    }

    private static void report(String label, List<LabelledPosition> sel, double[] cand, double k, Path scratch, boolean detail) throws Exception {
        int n = sel.size();
        int[] tunerOut = new int[n];
        for (int i = 0; i < n; i++) tunerOut[i] = TunerEvaluator.evaluateStatic(sel.get(i).pos(), cand);
        int[] prod = new int[n];
        int[] tunerIn = new int[n];
        SelectionProtocol.withCandidateLoaded(cand, scratch, () -> {
            Evaluator ev = new Evaluator(SelectionProtocol.configOf(cand));
            for (int i = 0; i < n; i++) {
                Board b = new Board(sel.get(i).pos().fen());
                int stm = ev.evaluate(b);
                prod[i] = Piece.isWhite(b.getActiveColor()) ? stm : -stm;
                tunerIn[i] = TunerEvaluator.evaluateStatic(sel.get(i).pos(), cand);
            }
            return null;
        });
        double mseOut = 0, mseIn = 0, mseProd = 0;
        int diffOut = 0, diffIn = 0;
        long absOut = 0;
        int maxOut = 0;
        List<String> examples = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            double o = sel.get(i).outcome();
            double sp = TunerEvaluator.sigmoid(prod[i], k), so = TunerEvaluator.sigmoid(tunerOut[i], k), si = TunerEvaluator.sigmoid(tunerIn[i], k);
            mseProd += (o - sp) * (o - sp);
            mseOut += (o - so) * (o - so);
            mseIn += (o - si) * (o - si);
            if (tunerOut[i] != prod[i]) {
                diffOut++;
                int d = Math.abs(tunerOut[i] - prod[i]);
                absOut += d;
                maxOut = Math.max(maxOut, d);
                if (examples.size() < 3) examples.add(sel.get(i).pos().fen() + " prod=" + prod[i] + " tuner=" + tunerOut[i]);
            }
            if (tunerIn[i] != prod[i]) diffIn++;
        }
        System.out.printf(java.util.Locale.ROOT,
                "%s: production_mse=%.10f tuner_mse=%.10f prod_minus_tuner=%.3e | positions differing tuner(as run) vs production=%d (max %d cp, mean %.2f cp)"
                        + " | tuner with candidate material in the mop-up: mse=%.10f differing=%d%n",
                label, mseProd / n, mseOut / n, (mseProd - mseOut) / n, diffOut, maxOut, diffOut == 0 ? 0.0 : (double) absOut / diffOut,
                mseIn / n, diffIn);
        if (detail) for (String e : examples) System.out.println("   e.g. " + e);
    }

    // ------------------------------------------------------------------ the tuner's text format, read back

    private static final Pattern PAIR = Pattern.compile("([A-Za-z_0-9]+)=(-?\\d+)");

    static double[] parse(Path file, double[] base) throws Exception {
        double[] p = base.clone();
        String section = "";
        int pstBase = -1;
        int row = 0;
        for (String raw : Files.readAllLines(file)) {
            String t = raw.trim();
            if (t.isEmpty() || t.startsWith("# ")) continue;
            if (t.startsWith("### ")) {
                String[] w = t.substring(4).split(" ");
                int pt = java.util.Arrays.asList("PAWN", "KNIGHT", "BISHOP", "ROOK", "QUEEN", "KING").indexOf(w[0]);
                pstBase = EvalParams.IDX_PST_START + pt * 128 + (w[1].equals("EG") ? 64 : 0);
                row = 0;
                continue;
            }
            if (t.startsWith("## ")) { section = t.substring(3); continue; }
            if (section.startsWith("PST")) {
                String[] cells = t.split(",");
                for (int f = 0; f < 8; f++) p[pstBase + row * 8 + f] = Integer.parseInt(cells[f].trim());
                row++;
                continue;
            }
            Matcher m = PAIR.matcher(t);
            List<String[]> pairs = new ArrayList<>();
            while (m.find()) pairs.add(new String[]{m.group(1), m.group(2)});
            String label = t.split("[ =]")[0];
            if (section.startsWith("MATERIAL")) {
                int pc = java.util.Arrays.asList(PIECES).indexOf(label);
                p[pc * 2] = Integer.parseInt(pairs.get(0)[1]);
                p[pc * 2 + 1] = Integer.parseInt(pairs.get(1)[1]);
            } else if (section.startsWith("PAWN STRUCTURE")) {
                if (t.startsWith("PASSED_MG")) fill(p, EvalParams.IDX_PASSED_MG_START, t);
                else if (t.startsWith("PASSED_EG")) fill(p, EvalParams.IDX_PASSED_EG_START, t);
                else if (label.equals("ISOLATED")) { p[EvalParams.IDX_ISOLATED_MG] = i(pairs, 0); p[EvalParams.IDX_ISOLATED_EG] = i(pairs, 1); }
                else if (label.equals("DOUBLED")) { p[EvalParams.IDX_DOUBLED_MG] = i(pairs, 0); p[EvalParams.IDX_DOUBLED_EG] = i(pairs, 1); }
            } else if (section.startsWith("KING SAFETY")) {
                if (t.startsWith("SHIELD_RANK2")) { p[EvalParams.IDX_SHIELD_RANK2] = i(pairs, 0); p[EvalParams.IDX_SHIELD_RANK3] = i(pairs, 1); }
                else if (t.startsWith("OPEN_FILE")) { p[EvalParams.IDX_OPEN_FILE] = i(pairs, 0); p[EvalParams.IDX_HALF_OPEN_FILE] = i(pairs, 1); }
                else if (t.startsWith("ATTACKER_WEIGHTS")) { for (int j = 0; j < 4; j++) p[EvalParams.IDX_ATK_KNIGHT + j] = i(pairs, j); }
                else if (t.startsWith("HANGING_PENALTY")) p[EvalParams.IDX_HANGING_PENALTY] = i(pairs, 0);
                else if (t.startsWith("KING_SAFETY_SCALE")) p[EvalParams.IDX_KING_SAFETY_SCALE] = i(pairs, 0);
                else if (t.startsWith("PIECE_ATTACKED_BY_PAWN_MG")) p[EvalParams.IDX_PIECE_ATK_BY_PAWN_MG] = i(pairs, 0);
            } else if (section.startsWith("MOBILITY")) {
                int start = label.equals("MG") ? EvalParams.IDX_MOB_MG_START : EvalParams.IDX_MOB_EG_START;
                for (int j = 0; j < 4; j++) p[start + j] = i(pairs, j);
            } else if (section.startsWith("MISC")) {
                switch (label) {
                    case "TEMPO" -> p[EvalParams.IDX_TEMPO] = i(pairs, 0);
                    case "BISHOP_PAIR" -> pair(p, EvalParams.IDX_BISHOP_PAIR_MG, pairs);
                    case "ROOK_ON_7TH" -> pair(p, EvalParams.IDX_ROOK_7TH_MG, pairs);
                    case "ROOK_OPEN_FILE" -> pair(p, EvalParams.IDX_ROOK_OPEN_FILE_MG, pairs);
                    case "ROOK_SEMI_OPEN" -> pair(p, EvalParams.IDX_ROOK_SEMI_OPEN_MG, pairs);
                    case "KNIGHT_OUTPOST" -> pair(p, EvalParams.IDX_KNIGHT_OUTPOST_MG, pairs);
                    case "CONNECTED_PAWN" -> pair(p, EvalParams.IDX_CONNECTED_PAWN_MG, pairs);
                    case "BACKWARD_PAWN" -> pair(p, EvalParams.IDX_BACKWARD_PAWN_MG, pairs);
                    case "ROOK_BEHIND_PASSER" -> pair(p, EvalParams.IDX_ROOK_BEHIND_PASSER_MG, pairs);
                    default -> throw new IllegalArgumentException("unknown misc line " + t);
                }
            }
        }
        return p;
    }

    private static int i(List<String[]> pairs, int j) { return Integer.parseInt(pairs.get(j)[1]); }

    private static void pair(double[] p, int idx, List<String[]> pairs) { p[idx] = i(pairs, 0); p[idx + 1] = i(pairs, 1); }

    private static void fill(double[] p, int start, String line) {
        String[] w = line.substring(line.indexOf(':') + 1).trim().split("\\s+");
        for (int j = 0; j < 6; j++) p[start + j] = Integer.parseInt(w[j]);
    }
}
