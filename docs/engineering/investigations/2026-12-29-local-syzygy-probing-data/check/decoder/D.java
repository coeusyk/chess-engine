import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.syzygy.SyzygyProbe;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

public class D {
    public static void main(String[] args) throws Exception {
        long stack = Long.parseLong(args[1]);
        Thread t = new Thread(null, () -> {
            try {
                Board b = new Board("8/8/8/4k3/8/8/8/1Q2K3 w - - 0 1");
                b.setSearchMode(true);
                SyzygyProbe p = new SyzygyProbe(SyzygyTables.open(args[0]));
                int w = p.wdl(b);
                System.out.println("stack " + stack + ": wdl=" + (w == SyzygyProbe.FAILED ? "FAILED" : w));
            } catch (Throwable x) {
                System.out.println("stack " + stack + ": ESCAPE " + x.getClass());
            }
        }, "probe", stack);
        t.start();
        t.join();
    }
}
