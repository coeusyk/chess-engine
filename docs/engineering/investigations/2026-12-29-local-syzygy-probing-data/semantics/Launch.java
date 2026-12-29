import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

/** The shipped UCI loop, with the shipped OnlineSyzygyProber pointed at a local endpoint instead of lichess. */
public class Launch {
    public static void main(String[] args) throws Exception {
        Class<?> appClass = Class.forName("coeusyk.game.chess.uci.UciApplication");
        Constructor<?> appCtor = appClass.getDeclaredConstructor();
        appCtor.setAccessible(true);
        Object app = appCtor.newInstance();
        Constructor<?> proberCtor = Class.forName("coeusyk.game.chess.uci.syzygy.OnlineSyzygyProber")
                .getDeclaredConstructor(boolean.class, String.class);
        proberCtor.setAccessible(true);
        Field field = appClass.getDeclaredField("onlineSyzygyProber");
        field.setAccessible(true);
        field.set(app, proberCtor.newInstance(true, args[0]));
        Method run = appClass.getDeclaredMethod("run");
        run.setAccessible(true);
        run.invoke(app);
    }
}
