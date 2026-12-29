package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** c4: all positions where production and delta-off choose different moves at depth 1..N. args: tsv maxDepth from */
public final class C4Moves {
    public static void main(String[] args) throws Exception {
        List<String> lines = Files.readAllLines(Path.of(args[0]));
        int hi = Integer.parseInt(args[1]);
        long t0 = System.nanoTime();
        int i = Integer.parseInt(args[2]), diffs = 0;
        for (; i < lines.size() && System.nanoTime() - t0 < 90_000_000_000L; i++) {
            String fen = lines.get(i).split("\t")[1];
            for (int d = 1; d <= hi; d++) {
                SearchResult a = C4Scan.mk(false).searchDepth(new Board(fen), d);
                SearchResult o = C4Scan.mk(true).searchDepth(new Board(fen), d);
                String am = C4Mirror.uci(a.bestMove(), false), om = C4Mirror.uci(o.bestMove(), false);
                if (!am.equals(om)) {
                    System.out.println("M\t" + d + "\t" + am + "\t" + a.scoreCp() + "\t" + om + "\t" + o.scoreCp() + "\t" + fen);
                    diffs++;
                    break;
                }
            }
        }
        System.out.println("upto=" + i + " diffs=" + diffs);
    }
}
