import coeusyk.game.chess.core.models.Board;
import java.io.*;
public class Ins {
    public static void main(String[] args) throws Exception {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        String f;
        while ((f = in.readLine()) != null) System.out.println(new Board(f).isInsufficientMaterial() ? 1 : 0);
    }
}
