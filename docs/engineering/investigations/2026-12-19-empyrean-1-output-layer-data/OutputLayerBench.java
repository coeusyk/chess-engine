package coeusyk.game.chess.core.eval.nnue;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.ShortVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

/**
 * Microbenchmark screen of output-layer kernels (revision 4, slice A2). One variant per fresh JVM:
 *
 *   java --add-modules jdk.incubator.vector -cp ENGINE.jar:CLASSES \
 *       coeusyk.game.chess.core.eval.nnue.OutputLayerBench NETWORK POSITIONS.tsv FIRST_ROW COUNT VARIANT
 *
 * Inputs are the real accumulators of COUNT positions (rows FIRST_ROW.. of a tab-separated file whose first column is
 * a FEN), taken from the side to move's view as networkScore takes them. Prints one line: the bytes the thread
 * allocated over the kernel's first 100,000 calls and their time, the number of inputs (plus three synthetic extremes)
 * on which the kernel differs from NnueEvaluator.dotCreluScalar, and the median time per call over 7 batches of
 * 1,000,000 calls after 2,000,000 warm-up calls, with the bytes allocated during those batches.
 */
public final class OutputLayerBench {

    private static short[] w;
    private static int[] wi;
    private static int qa;
    private static short[] scratchS;
    private static int[] scratchI;

    private static final VectorSpecies<Short> SP = ShortVector.SPECIES_PREFERRED;
    private static final VectorSpecies<Integer> IP = VectorSpecies.of(int.class, SP.vectorShape());
    /** Half the preferred width: as many short lanes as the preferred int species has, so one conversion widens them. */
    private static final VectorSpecies<Short> SH =
            VectorSpecies.of(short.class, jdk.incubator.vector.VectorShape.forBitSize(SP.vectorBitSize() / 2));

    interface Kernel {
        long dot(short[] us, short[] them);
    }

    /** V1: the long reference loop. */
    static long v1(short[] us, short[] them) {
        return NnueEvaluator.dotCreluScalar(us, them, w, qa);
    }

    /** V2: one int loop per half, clamp inline. */
    static long v2(short[] us, short[] them) {
        final short[] ww = w;
        final int q = qa;
        int n = us.length;
        int s = 0;
        for (int i = 0; i < n; i++) {
            s += Math.min(Math.max(us[i], 0), q) * ww[i];
        }
        for (int i = 0; i < n; i++) {
            s += Math.min(Math.max(them[i], 0), q) * ww[n + i];
        }
        return s;
    }

    /** V3: clamp into a short buffer, then a plain int dot product over short arrays. */
    static long v3(short[] us, short[] them) {
        final short[] ww = w;
        final short[] c = scratchS;
        final int q = qa;
        int n = us.length;
        for (int i = 0; i < n; i++) {
            c[i] = (short) Math.min(Math.max(us[i], 0), q);
        }
        for (int i = 0; i < n; i++) {
            c[n + i] = (short) Math.min(Math.max(them[i], 0), q);
        }
        int s = 0;
        for (int i = 0; i < 2 * n; i++) {
            s += c[i] * ww[i];
        }
        return s;
    }

    /** V4: V3 with the dot product in the paired multiply-add form. */
    static long v4(short[] us, short[] them) {
        final short[] ww = w;
        final short[] c = scratchS;
        final int q = qa;
        int n = us.length;
        for (int i = 0; i < n; i++) {
            c[i] = (short) Math.min(Math.max(us[i], 0), q);
        }
        for (int i = 0; i < n; i++) {
            c[n + i] = (short) Math.min(Math.max(them[i], 0), q);
        }
        int s = 0;
        for (int i = 0; i < n; i++) {
            s += c[2 * i] * ww[2 * i] + c[2 * i + 1] * ww[2 * i + 1];
        }
        return s;
    }

    /**
     * V5: the vector kernel with fewer temporaries: activations loaded at half the preferred width and widened to
     * int once (one conversion per block instead of two halves), weights already widened to int at load.
     */
    static long v5(short[] us, short[] them) {
        final int[] ww = wi;
        int n = us.length;
        int step = SH.length();
        ShortVector zero = ShortVector.zero(SH);
        ShortVector top = ShortVector.broadcast(SH, (short) qa);
        IntVector acc = IntVector.zero(IP);
        for (int i = 0; i < n; i += step) {
            IntVector a = (IntVector) ShortVector.fromArray(SH, us, i).max(zero).min(top)
                    .convertShape(VectorOperators.S2I, IP, 0);
            acc = a.mul(IntVector.fromArray(IP, ww, i)).add(acc);
            IntVector b = (IntVector) ShortVector.fromArray(SH, them, i).max(zero).min(top)
                    .convertShape(VectorOperators.S2I, IP, 0);
            acc = b.mul(IntVector.fromArray(IP, ww, n + i)).add(acc);
        }
        return acc.reduceLanes(VectorOperators.ADD);
    }

    /** V6: clamp into an int buffer, then an all-int dot product with int weights. */
    static long v6(short[] us, short[] them) {
        final int[] ww = wi;
        final int[] c = scratchI;
        final int q = qa;
        int n = us.length;
        for (int i = 0; i < n; i++) {
            c[i] = Math.min(Math.max(us[i], 0), q);
        }
        for (int i = 0; i < n; i++) {
            c[n + i] = Math.min(Math.max(them[i], 0), q);
        }
        int s = 0;
        for (int i = 0; i < 2 * n; i++) {
            s += c[i] * ww[i];
        }
        return s;
    }

    /** V7: V6 fused, short activations times int weights in one loop per half. */
    static long v7(short[] us, short[] them) {
        final int[] ww = wi;
        final int q = qa;
        int n = us.length;
        int s = 0;
        for (int i = 0; i < n; i++) {
            s += Math.min(Math.max(us[i], 0), q) * ww[i];
        }
        for (int i = 0; i < n; i++) {
            s += Math.min(Math.max(them[i], 0), q) * ww[n + i];
        }
        return s;
    }

    /** V8: V5 split into one small method per perspective that returns an int, so no vector crosses a call. */
    static long v8(short[] us, short[] them) {
        return (long) half(us, 0) + half(them, us.length);
    }

    private static int half(short[] acc, int weightOffset) {
        final int[] ww = wi;
        int n = acc.length;
        int step = SH.length();
        ShortVector zero = ShortVector.zero(SH);
        ShortVector top = ShortVector.broadcast(SH, (short) qa);
        IntVector sum = IntVector.zero(IP);
        for (int i = 0; i < n; i += step) {
            IntVector x = (IntVector) ShortVector.fromArray(SH, acc, i).max(zero).min(top)
                    .convertShape(VectorOperators.S2I, IP, 0);
            sum = x.mul(IntVector.fromArray(IP, ww, weightOffset + i)).add(sum);
        }
        return sum.reduceLanes(VectorOperators.ADD);
    }

    public static void main(String[] args) throws Exception {
        NnueNetwork net = NnueNetwork.load(Path.of(args[0]));
        List<String> lines = Files.readAllLines(Path.of(args[1]));
        int first = Integer.parseInt(args[2]);
        int count = Integer.parseInt(args[3]);
        String variant = args[4];

        NnueEvaluator ev = new NnueEvaluator(net);
        short[][] us = new short[count + 3][];
        short[][] them = new short[count + 3][];
        for (int k = 0; k < count; k++) {
            Board b = new Board(lines.get(first - 1 + k).split("\t")[0]);
            ev.reset(b);
            boolean white = Piece.isWhite(b.getActiveColor());
            us[k] = ev.currentAccumulator(white ? Piece.White : Piece.Black).clone();
            them[k] = ev.currentAccumulator(white ? Piece.Black : Piece.White).clone();
        }
        int width = us[0].length;
        for (int e = 0; e < 3; e++) {
            us[count + e] = new short[width];
            them[count + e] = new short[width];
            for (int i = 0; i < width; i++) {
                short v = e == 0 ? Short.MAX_VALUE : e == 1 ? (short) -Short.MAX_VALUE : (short) ((i % 2 == 0) ? 32767 : -32767);
                us[count + e][i] = v;
                them[count + e][i] = (short) (e == 2 ? -v : v);
            }
        }
        w = net.outputWeights();
        qa = net.qa();
        if (!NnueEvaluator.dotFitsInt(w, qa)) {
            throw new IllegalStateException("dotFitsInt is false for this network");
        }
        wi = new int[w.length];
        int maxAbsW = 0;
        for (int i = 0; i < w.length; i++) {
            wi[i] = w[i];
            maxAbsW = Math.max(maxAbsW, Math.abs(w[i]));
        }
        scratchS = new short[2 * width];
        scratchI = new int[2 * width];

        Kernel k = switch (variant) {
            case "V0" -> (u, t) -> NnueAccumulatorVectorOps.dotCrelu(u, t, w, qa);
            case "V1" -> OutputLayerBench::v1;
            case "V2" -> OutputLayerBench::v2;
            case "V3" -> OutputLayerBench::v3;
            case "V4" -> OutputLayerBench::v4;
            case "V5" -> OutputLayerBench::v5;
            case "V6" -> OutputLayerBench::v6;
            case "V7" -> OutputLayerBench::v7;
            case "V8" -> OutputLayerBench::v8;
            default -> throw new IllegalArgumentException(variant);
        };

        com.sun.management.ThreadMXBean mx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        long sink = 0;
        long b0 = mx.getCurrentThreadAllocatedBytes();
        long t0 = System.nanoTime();
        for (int i = 0, j = 0; i < 100_000; i++) {
            sink += k.dot(us[j], them[j]);
            if (++j == count) j = 0;
        }
        long t1 = System.nanoTime();
        long b1 = mx.getCurrentThreadAllocatedBytes();

        int bad = 0;
        for (int i = 0; i < count + 3; i++) {
            if (k.dot(us[i], them[i]) != NnueEvaluator.dotCreluScalar(us[i], them[i], w, qa)) {
                bad++;
            }
        }

        for (int i = 0, j = 0; i < 2_000_000; i++) {
            sink += k.dot(us[j], them[j]);
            if (++j == count) j = 0;
        }
        double[] ns = new double[7];
        long b2 = mx.getCurrentThreadAllocatedBytes();
        for (int r = 0; r < 7; r++) {
            long s = System.nanoTime();
            for (int i = 0, j = 0; i < 1_000_000; i++) {
                sink += k.dot(us[j], them[j]);
                if (++j == count) j = 0;
            }
            ns[r] = (System.nanoTime() - s) / 1_000_000.0;
        }
        long b3 = mx.getCurrentThreadAllocatedBytes();
        Arrays.sort(ns);
        System.out.printf("%s width=%d qa=%d maxAbsW=%d species=%s first100k_bytes=%d first100k_ms=%.1f mismatches=%d"
                        + " ns_per_call_median=%.2f ns_min=%.2f ns_max=%.2f steady_bytes=%d sink=%d%n",
                variant, width, qa, maxAbsW, SP, b1 - b0, (t1 - t0) / 1e6, bad, ns[3], ns[0], ns[6], b3 - b2, sink);
    }
}
