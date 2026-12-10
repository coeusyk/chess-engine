package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * Per-position production-evaluator scores of whole parameter files, the input of tools/stratified_error_report.py (#481).
 * The evaluation front end of that script: the production evaluator is Java, so the scores are written to a TSV and the
 * statistics are done in Python. It follows the ResidualProbe pattern of 2026-12-08-pawn-structure-parameters-data and reuses
 * its parameter-file reader, so it has to be compiled with ResidualProbe.java and run on the class path of the modules:
 *
 *   javac -cp CP -d probe-classes ResidualProbe.java CandidateEvalDump.java
 *   java -cp probe-classes:CP coeusyk.game.chess.tuner.CandidateEvalDump selection train.epd train.provenance.jsonl scratch-dir out.tsv production=- name=params.txt ...
 *   java -cp probe-classes:CP coeusyk.game.chess.tuner.CandidateEvalDump epd split.epd scratch-dir out.tsv production=- name=params.txt ...
 *
 * Mode "selection" scores the selection carve of the training split (seed 411, 10 percent, the carve of the tuner run), mode "epd"
 * scores every position the tuner's loader accepts from one EPD file. Each column is one parameter set, loaded in full into the
 * production evaluator (SelectionProtocol.withCandidateLoaded), and holds the White-relative integer score. "production=-" is the
 * parameter set of the build (no file). Columns: key (the position key), outcome (the label the tuner trains on), one per set.
 */
public final class CandidateEvalDump {

    public static void main(String[] a) throws Exception {
        List<LabelledPosition> positions;
        int next;
        if (a[0].equals("selection")) {
            List<LabelledPosition> all = PositionLoader.loadEpd(Path.of(a[1]), 2_000_000);
            positions = SelectionProtocol.carve(all, SelectionProtocol.loadProvenance(Path.of(a[2])), 411, 10).selection();
            next = 3;
        } else if (a[0].equals("epd")) {
            positions = PositionLoader.loadEpd(Path.of(a[1]), Integer.MAX_VALUE);
            next = 2;
        } else {
            throw new IllegalArgumentException("mode must be selection or epd");
        }
        Path scratch = Path.of(a[next]);
        Files.createDirectories(scratch);
        Path out = Path.of(a[next + 1]);
        double[] production = EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval());
        List<String> names = new ArrayList<>();
        List<int[]> columns = new ArrayList<>();
        for (int c = next + 2; c < a.length; c++) {
            int eq = a[c].indexOf('=');
            String name = a[c].substring(0, eq);
            String file = a[c].substring(eq + 1);
            double[] cand = file.equals("-") ? production : ResidualProbe.parse(Path.of(file), production);
            int[] col = new int[positions.size()];
            SelectionProtocol.withCandidateLoaded(cand, scratch, () -> {
                Evaluator ev = new Evaluator(SelectionProtocol.configOf(cand));
                for (int i = 0; i < col.length; i++) {
                    Board b = new Board(positions.get(i).pos().fen());
                    int stm = ev.evaluate(b);
                    col[i] = Piece.isWhite(b.getActiveColor()) ? stm : -stm;
                }
                return null;
            });
            names.add(name);
            columns.add(col);
        }
        try (PrintWriter w = new PrintWriter(Files.newBufferedWriter(out))) {
            w.println("key\toutcome\t" + String.join("\t", names));
            for (int i = 0; i < positions.size(); i++) {
                StringBuilder sb = new StringBuilder(PositionLoader.positionKey(positions.get(i).pos().fen()));
                sb.append('\t').append(positions.get(i).outcome());
                for (int[] col : columns) sb.append('\t').append(col[i]);
                w.println(sb);
            }
        }
        System.out.println("positions=" + positions.size() + " columns=" + names);
    }
}
