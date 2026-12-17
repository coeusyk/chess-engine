import coeusyk.game.chess.core.eval.*;
import coeusyk.game.chess.core.models.*;
import java.lang.reflect.Field;
import java.nio.file.*;
import java.util.*;

/** Definition check of step 9: the counts of the implemented term against FeatureDump's columns.
 *  Arguments: fens feat.tsv. Extra attackers and ring hits are read from the evaluator's counters, weak squares follow from
 *  the "king pressure" line of explainEval. */
public class CountCheck {
    public static void main(String[] a) throws Exception {
        List<String> fens = Files.readAllLines(Path.of(a[0])), feat = Files.readAllLines(Path.of(a[1]));
        List<String> names = Arrays.asList(feat.get(0).split("\t"));
        int m = names.indexOf("K.multi"), r = names.indexOf("K.ringHits"), w = names.indexOf("K.weakRing");
        Evaluator ev = new Evaluator();
        int differing = 0, active = 0;
        for (int i = 0; i < fens.size(); i++) {
            Board b = new Board(fens.get(i));
            String line = ev.explainEval(b).lines().filter(l -> l.contains("king pressure")).findFirst().orElseThrow();
            int term = Integer.parseInt(line.replaceAll(".*mg=\\s*([+-]\\d+).*", "$1"));
            int multi = extra(ev, "White", b.getWhiteQueens()) - extra(ev, "Black", b.getBlackQueens());
            int hits = get(ev, "tempWhiteRingHits") - get(ev, "tempBlackRingHits");
            int rest = term - 12 * multi - 5 * hits;
            String[] f = feat.get(i + 1).split("\t");
            if (multi != num(f[m]) || hits != num(f[r]) || rest != 3 * num(f[w])) {
                if (differing++ < 5) System.out.println("differs: " + fens.get(i) + " " + multi + " " + hits + " " + rest + " | " + f[m] + " " + f[r] + " " + f[w]);
            }
            if (term != 0) active++;
        }
        System.out.println("positions " + fens.size() + ", with a term " + active + ", differing " + differing);
    }
    static int num(String s) { return (int) Math.round(Double.parseDouble(s)); }
    static int extra(Evaluator ev, String side, long queens) throws Exception {
        return queens == 0 ? 0 : Math.max(0, get(ev, "temp" + side + "Attackers") - 1);
    }
    static int get(Evaluator ev, String name) throws Exception {
        Field f = Evaluator.class.getDeclaredField(name); f.setAccessible(true); return f.getInt(ev);
    }
}
