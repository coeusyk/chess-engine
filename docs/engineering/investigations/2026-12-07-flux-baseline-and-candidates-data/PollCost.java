import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.BooleanSupplier;

// Cost of one hard-stop poll as the UCI engine wires it: an atomic read, then a nanoTime() based time check.
public class PollCost {
    public static void main(String[] args) {
        AtomicBoolean stop = new AtomicBoolean();
        long start = System.nanoTime();
        BooleanSupplier flagOnly = stop::get;
        BooleanSupplier timed = () -> stop.get() || 3_600_000L <= (System.nanoTime() - start) / 1_000_000L;
        for (int round = 0; round < 8; round++) {
            System.out.printf("round %d flag %.2f ns, timed %.2f ns%n", round, perCall(flagOnly), perCall(timed));
        }
    }

    private static double perCall(BooleanSupplier poll) {
        int calls = 100_000_000;
        int hits = 0;
        long x = 1;
        long t0 = System.nanoTime();
        for (int i = 0; i < calls; i++) {
            x ^= x << 13;
            x ^= x >>> 7;
            if (poll.getAsBoolean()) hits++;
        }
        long t1 = System.nanoTime();
        if (hits + x == 42) System.out.println();
        return (t1 - t0) / (double) calls;
    }
}
