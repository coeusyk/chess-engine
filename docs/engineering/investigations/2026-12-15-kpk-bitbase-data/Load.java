/** One fresh JVM: milliseconds to initialise the table class, which reads the embedded file. */
public class Load { public static void main(String[] a) throws Exception { new coeusyk.game.chess.core.models.Board(); long t = System.nanoTime(); Class.forName("coeusyk.game.chess.core.eval.Kpk"); System.out.println((System.nanoTime() - t) / 1e6); } }
