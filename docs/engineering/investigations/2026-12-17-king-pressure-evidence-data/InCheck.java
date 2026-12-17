import coeusyk.game.chess.core.models.*;
import java.nio.file.*;

/** 1 if the side to move is in check, else 0, one line per FEN. */
public class InCheck {
    public static void main(String[] a) throws Exception {
        StringBuilder out = new StringBuilder();
        for (String fen : Files.readAllLines(Path.of(a[0]))) {
            Board b = new Board(fen);
            out.append(b.isActiveColorInCheck() ? 1 : 0).append('\n');
        }
        Files.writeString(Path.of(a[1]), out);
    }
}
