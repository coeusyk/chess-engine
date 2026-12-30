import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

/**
 * Starts the engine with a known memory behaviour beside it, to show what heap_growth.py sees. Never part of a build.
 * heap N: keeps N KiB more every second. garbage N: allocates N KiB a second and keeps nothing. direct N: keeps N KiB a second outside the heap.
 */
public final class LeakControl {
    private static final List<Object> KEPT = new ArrayList<>();
    private static volatile Object last;

    public static void main(String[] args) throws Exception {
        int bytes = Integer.parseInt(args[1]) * 1024 / 10;
        Thread thread = new Thread(() -> {
            while (true) {
                switch (args[0]) {
                    case "heap" -> KEPT.add(new byte[bytes]);
                    case "direct" -> KEPT.add(ByteBuffer.allocateDirect(bytes));
                    default -> last = new byte[bytes];
                }
                try {
                    Thread.sleep(100);
                } catch (InterruptedException e) {
                    return;
                }
            }
        });
        thread.setDaemon(true);
        thread.start();
        coeusyk.game.chess.uci.UciApplication.main(new String[0]);
    }
}
