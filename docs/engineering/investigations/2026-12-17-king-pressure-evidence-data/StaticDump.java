import coeusyk.game.chess.core.eval.*;
import coeusyk.game.chess.core.models.*;
import java.nio.file.*;
import java.util.*;

/** One static score per FEN, white point of view. Optional KEY=VALUE arguments set EvalParams statics first. */
public class StaticDump {
    public static void main(String[] a) throws Exception {
        for (int i = 2; i < a.length; i++) {
            String[] kv = a[i].split("=");
            EvalParams.class.getField(kv[0]).setInt(null, Integer.parseInt(kv[1]));
        }
        Evaluator ev = new Evaluator();
        StringBuilder out = new StringBuilder();
        for (String fen : Files.readAllLines(Path.of(a[0]))) {
            Board b = new Board(fen);
            int s = ev.evaluate(b);
            out.append(fen.split(" ")[1].equals("w") ? s : -s).append('\n');
        }
        Files.writeString(Path.of(a[1]), out);
    }
}
