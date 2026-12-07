import java.lang.reflect.Method;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Random;

/**
 * Differential test of move legality between two engine jars. The reference jar keeps the current filterLegal, the
 * candidate jar the direct one. Random games are played on the reference's moves, and at every position the four
 * public generators must return the same packed moves in the same order.
 *
 * Usage: java FilterLegalDiff.java reference.jar candidate.jar [gamesPerStart]
 */
public class FilterLegalDiff {

    private static final String[] STARTS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
            // En passant: horizontal and diagonal pins, and an en passant capture that answers a check.
            "8/8/8/K2pP2r/8/8/8/4k3 w - d6 0 1",
            "8/8/8/8/k2Pp2R/8/8/4K3 b - d3 0 1",
            "7b/8/8/3pP3/8/8/1K6/4k3 w - d6 0 1",
            "8/8/8/2k5/3Pp3/8/8/4K3 b - d3 0 1",
            // Pins on every line with sliders on both sides, and checks that can be blocked or captured.
            "4k3/4r3/8/b6q/8/2N1R3/3PBP2/r2QK2R w K - 0 1",
            "R2qk2r/3pbp2/2n1r3/8/B6Q/8/4R3/4K3 b k - 0 1",
            // Double checks and king moves along the checking line.
            "4k3/8/8/8/8/5n2/4r3/4K3 w - - 0 1",
            "4k3/8/8/8/8/8/8/r3K2r w - - 0 1",
    };

    public static void main(String[] args) throws Exception {
        Engine reference = new Engine(args[0]);
        Engine candidate = new Engine(args[1]);
        int games = args.length > 2 ? Integer.parseInt(args[2]) : 2000;
        Random random = new Random(400L);
        long positions = 0;
        long inCheck = 0;
        int[] a = new int[256];
        int[] b = new int[256];
        for (String start : STARTS) {
            for (int game = 0; game < games; game++) {
                Object referenceBoard = reference.board(start);
                Object candidateBoard = candidate.board(start);
                for (int ply = 0; ply < 80; ply++) {
                    for (String generator : new String[] {"generateCaptures", "generateNonPawnCaptures", "appendPawnCaptures"}) {
                        check(reference, referenceBoard, candidate, candidateBoard, generator, a, b);
                    }
                    int count = check(reference, referenceBoard, candidate, candidateBoard, "generate", a, b);
                    positions++;
                    if ((boolean) reference.inCheck.invoke(referenceBoard)) inCheck++;
                    if (count == 0) break;
                    int move = a[random.nextInt(count)];
                    reference.makeMove.invoke(referenceBoard, move);
                    candidate.makeMove.invoke(candidateBoard, move);
                }
            }
        }
        System.out.println("identical positions=" + positions + " in_check=" + inCheck);
    }

    private static int check(Engine reference, Object referenceBoard, Engine candidate, Object candidateBoard,
                             String generator, int[] a, int[] b) throws Exception {
        int expected = reference.generate(generator, referenceBoard, a);
        int actual = candidate.generate(generator, candidateBoard, b);
        if (!Arrays.equals(a, 0, expected, b, 0, actual)) {
            throw new AssertionError(generator + " differs in " + reference.toFen.invoke(referenceBoard)
                    + " expected " + Arrays.toString(Arrays.copyOf(a, expected))
                    + " actual " + Arrays.toString(Arrays.copyOf(b, actual)));
        }
        return expected;
    }

    /** One jar, loaded on its own so both versions of the same classes can run side by side. */
    private static final class Engine {
        final Class<?> boardClass;
        final Class<?> generatorClass;
        final Method makeMove;
        final Method inCheck;
        final Method toFen;
        final Method generate;
        final Method captures;
        final Method nonPawnCaptures;
        final Method pawnCaptures;

        Engine(String jar) throws Exception {
            ClassLoader loader = new URLClassLoader(new URL[] {Path.of(jar).toUri().toURL()},
                    ClassLoader.getPlatformClassLoader());
            boardClass = loader.loadClass("coeusyk.game.chess.core.models.Board");
            generatorClass = loader.loadClass("coeusyk.game.chess.core.movegen.MovesGenerator");
            makeMove = boardClass.getMethod("makeMove", int.class);
            inCheck = boardClass.getMethod("isActiveColorInCheck");
            toFen = boardClass.getMethod("toFen");
            generate = generatorClass.getMethod("generate", boardClass, int[].class);
            captures = generatorClass.getMethod("generateCaptures", boardClass, int[].class);
            nonPawnCaptures = generatorClass.getMethod("generateNonPawnCaptures", boardClass, int[].class);
            pawnCaptures = generatorClass.getMethod("appendPawnCaptures", boardClass, int[].class, int.class);
        }

        Object board(String fen) throws Exception {
            return boardClass.getConstructor(String.class).newInstance(fen);
        }

        int generate(String name, Object board, int[] dest) throws Exception {
            return switch (name) {
                case "generate" -> (int) generate.invoke(null, board, dest);
                case "generateCaptures" -> (int) captures.invoke(null, board, dest);
                case "generateNonPawnCaptures" -> (int) nonPawnCaptures.invoke(null, board, dest);
                // From a non-zero start, so the range filter is exercised and the prefix must survive.
                default -> {
                    dest[0] = 1;
                    dest[1] = 2;
                    yield (int) pawnCaptures.invoke(null, board, dest, 2);
                }
            };
        }
    }
}
