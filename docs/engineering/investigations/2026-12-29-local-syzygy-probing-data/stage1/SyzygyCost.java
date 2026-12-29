import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** What ranking the root costs: java -cp ENGINE.jar SyzygyCost.java TABLES FENS (one FEN a line). No engine process, one thread. */
public class SyzygyCost {
    public static void main(String[] args) throws Exception {
        List<String> fens = Files.readAllLines(Path.of(args[1]));
        long t = System.nanoTime();
        SyzygyTables tables = SyzygyTables.open(args[0]);
        System.out.printf("open: %.1f ms, %d WDL and %d DTZ files%n", (System.nanoTime() - t) / 1e6, tables.wdlFiles(), tables.dtzFiles());
        LocalSyzygyProber prober = new LocalSyzygyProber(tables, true);
        for (int round = 1; round <= 5; round++) {
            long[] ns = new long[fens.size()];
            int ranked = 0;
            long moves = 0;
            for (int i = 0; i < ns.length; i++) {
                Board board = new Board(fens.get(i));
                ArrayList<Move> list = new ArrayList<>();
                new MovesGenerator(board, list);
                moves += list.size();
                t = System.nanoTime();
                if (prober.rankRootMoves(board, list)) ranked++;
                ns[i] = System.nanoTime() - t;
            }
            long first = ns[0], sum = Arrays.stream(ns).sum();
            Arrays.sort(ns);
            System.out.printf("round %d: %d of %d roots ranked, %.1f moves each; first root %.2f ms, median %.0f us, 99 percent %.0f us, most %.2f ms, %.2f us a move%n",
                    round, ranked, ns.length, (double) moves / ns.length, first / 1e6, ns[ns.length / 2] / 1e3, ns[(int) (0.99 * ns.length)] / 1e3, ns[ns.length - 1] / 1e6, sum / 1e3 / moves);
        }
    }
}
