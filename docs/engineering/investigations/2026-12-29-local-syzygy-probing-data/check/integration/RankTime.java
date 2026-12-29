import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.ArrayList;

/** Wall time of the root ranking, per FEN on stdin: the longest ones. */
public class RankTime {
    public static void main(String[] args) throws Exception {
        SyzygyTables tables = SyzygyTables.open(args[0]);
        LocalSyzygyProber prober = new LocalSyzygyProber(tables, true);
        ArrayList<String> fens = new ArrayList<>();
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        for (String f = in.readLine(); f != null; f = in.readLine()) fens.add(f.split("\\|")[0]);
        for (int round = 0; round < 2; round++) {
            long total = 0, worst = 0; String at = null;
            for (String fen : fens) {
                Board b = new Board(fen).snapshotForSearch().newBoard();
                ArrayList<Move> moves = new ArrayList<>();
                new MovesGenerator(b, moves);
                long t = System.nanoTime();
                prober.rankRootMoves(b, moves);
                long d = System.nanoTime() - t;
                total += d;
                if (d > worst) { worst = d; at = fen; }
            }
            System.out.println("round " + round + " mean ms " + total / 1e6 / fens.size() + " worst ms " + worst / 1e6 + " " + at);
        }
    }
}
