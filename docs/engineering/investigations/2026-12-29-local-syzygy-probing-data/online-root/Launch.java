import coeusyk.game.chess.uci.UciApplication;
import java.lang.reflect.*;
import java.util.*;
/** Shipped UCI loop; the shipped online prober is pointed at a local server. */
public class Launch {
    public static void main(String[] args) throws Exception {
        String endpoint = args[0];
        Class<?> app = Class.forName("coeusyk.game.chess.uci.UciApplication");
        Class<?> prober = Class.forName("coeusyk.game.chess.uci.syzygy.OnlineSyzygyProber");
        Constructor<?> c = prober.getDeclaredConstructor(boolean.class, String.class);
        c.setAccessible(true);
        Constructor<?> ac = app.getDeclaredConstructors()[0];
        ac.setAccessible(true);
        Object a = ac.newInstance();
        Field f = app.getDeclaredField("onlineSyzygyProber"); f.setAccessible(true); f.set(a, c.newInstance(true, endpoint));
        Field on = app.getDeclaredField("syzygyOnline"); on.setAccessible(true); on.set(a, args.length < 2 || !args[1].equals("off"));
        Method run = app.getDeclaredMethod("run"); run.setAccessible(true); run.invoke(a);
    }
}
