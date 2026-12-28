import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * Turns the output of coeusyk.game.chess.core.tools.PgnReplayer into the input of overhead_driver.py and counts the
 * moves that have no score and depth in the PGN (answered without any info line) by whether they were the only legal
 * move.
 *
 *   java -cp engine-uci.jar coeusyk.game.chess.core.tools.PgnReplayer match.pgn > plies.tsv
 *   java -cp engine-uci.jar Positions.java plies.tsv 400 > overhead-positions.tsv
 *
 * Output, one line per game with at least the given number of plies: game index, start FEN, the moves, and the number of
 * legal moves before each of them.
 */
public class Positions {
    public static void main(String[] args) throws Exception {
        int minPlies = Integer.parseInt(args[1]);
        List<String> out = new ArrayList<>();
        List<String> moves = new ArrayList<>();
        List<Integer> legal = new ArrayList<>();
        String game = null;
        String start = null;
        long total = 0, forced = 0, searched = 0;
        for (String line : Files.readAllLines(Path.of(args[0]), StandardCharsets.UTF_8)) {
            String[] f = line.split("\t", -1);
            if (f[0].equals("GAME")) {
                add(out, game, start, moves, legal, minPlies);
                game = f[1];
                start = f[6];
                moves.clear();
                legal.clear();
            } else if (f[0].equals("PLY")) {
                Board board = new Board(f[5]);
                int count = new MovesGenerator(board).getActiveMoves(board.getActiveColor()).size();
                moves.add(f[4]);
                legal.add(count);
                total++;
                if (f[15].isEmpty()) {   // depth
                    if (count == 1) forced++; else searched++;
                }
            }
        }
        add(out, game, start, moves, legal, minPlies);
        System.out.println("# game\tstart_fen\tmoves\tlegal_moves_before_each");
        out.forEach(System.out::println);
        System.err.println("plies " + total + ", without a score: " + (forced + searched) + ", of these only one legal move "
                + forced + ", more than one " + searched + ", games written " + out.size());
    }

    private static void add(List<String> out, String game, String start, List<String> moves, List<Integer> legal,
                            int minPlies) {
        if (game == null || moves.size() < minPlies) {
            return;
        }
        out.add(game + "\t" + start + "\t" + String.join(" ", moves) + "\t"
                + legal.stream().map(String::valueOf).collect(java.util.stream.Collectors.joining(" ")));
    }
}
