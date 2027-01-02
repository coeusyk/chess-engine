package coeusyk.game.chess.uci;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.DataOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.function.Predicate;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import static coeusyk.game.chess.uci.NnueTestFiles.writeNnueFile;
import static coeusyk.game.chess.uci.NnueTestFiles.writeTinyNnueFile;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The default evaluator, and the engine half of fail-closed NNUE experiments: the bundled Empyrean I is used when nobody
 * chooses, and an engine that cannot use the network it needs, by default or by {@code EvalType=NNUE},
 * exits with status 2 instead of playing Classical, whatever {@code StrictNnue} says
 * (the option stays accepted, and still rejects an unknown EvalType value). Every test runs a fresh engine process, because the behavior under test is the process ending.
 * The engine cannot see an option that arrives under a misspelled name; {@link
 * #misspelledOptionNameIsOutOfScopeForTheEngine()} pins that limit.
 */
class StrictNnueIntegrationTest {
    private static final String BUNDLED_LINE = "info string NNUE network sha256 " + BundledNetwork.SHA256 + " (bundled)";
    private static final List<String> VECTOR_MODULE = List.of("--add-modules", "jdk.incubator.vector");

    private Engine engine;

    @AfterEach
    void cleanup() {
        if (engine != null) {
            engine.close();
        }
    }

    @Test
    void uciListsStrictNnueOptionDefaultFalse() throws Exception {
        engine = Engine.start();
        engine.send("uci");
        assertNotNull(engine.await(l -> l.equals("option name StrictNnue type check default false"), 5));
    }

    /** What a user gets who changes nothing: the same network in a plain start and with the vector module, and a search by it. */
    @Test
    void theDefaultEvaluatorIsTheBundledNetworkWithAndWithoutTheVectorModule() throws Exception {
        for (List<String> jvmArgs : List.of(List.<String>of(), VECTOR_MODULE)) {
            engine = Engine.start(jvmArgs, System.getProperty("java.class.path"));
            engine.send("uci");
            assertNotNull(engine.await(l -> l.equals("option name EvalType type combo default NNUE var Classical var NNUE"), 10));
            assertNotNull(engine.await(l -> l.equals("uciok"), 5));
            engine.send("isready");
            assertNotNull(engine.await(l -> l.equals("info string NNUE network loaded: vex-own-1"), 10), jvmArgs.toString());
            assertNotNull(engine.await(l -> l.equals(BUNDLED_LINE), 5), jvmArgs.toString());
            assertNotNull(engine.await(l -> l.equals("readyok"), 10), jvmArgs.toString());
            engine.send("position startpos");
            engine.send("go depth 4");
            assertNotNull(engine.await(l -> l.matches("bestmove [a-h][1-8][a-h][1-8].*"), 20), jvmArgs.toString());
            engine.send("eval");
            assertNotNull(engine.await(l -> l.startsWith("info string --- nnue eval breakdown"), 5), jvmArgs.toString());

            List<String> history = engine.history();
            assertEquals(jvmArgs.isEmpty(), history.stream().anyMatch(l -> l.contains("without the vector module")), history.toString());
            assertEquals(1, history.stream().filter(BUNDLED_LINE::equals).count(), history.toString());
            assertTrue(history.stream().noneMatch(l -> l.contains("transposition table cleared")),
                    "the first search is no change of evaluator: " + history);
            engine.close();
        }
    }

    @Test
    void classicalIsOneOptionAwayAndLoadsNoNetwork() throws Exception {
        engine = Engine.start();
        engine.send("setoption name EvalType value Classical");
        engine.send("isready");
        assertNotNull(engine.await(l -> l.equals("readyok"), 10));
        engine.send("position startpos");
        engine.send("go depth 4");
        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 10));
        engine.send("eval");
        assertNotNull(engine.await(l -> l.startsWith("info string --- eval breakdown"), 5));
        assertTrue(engine.history().stream().noneMatch(l -> l.contains("NNUE")), engine.history().toString());
    }

    /** EvalFile needs no EvalType any more, because the evaluator that reads it is the default. */
    @Test
    void aNamedNetworkTakesThePlaceOfTheBundledOneWithoutEvalType(@TempDir Path dir) throws Exception {
        Path net = dir.resolve("tiny.nnue");
        writeTinyNnueFile(net, "12121212-1212-1212-1212-121212121212");
        engine = Engine.start();
        engine.send("setoption name EvalFile value " + net);
        engine.send("isready");
        assertNotNull(engine.await(l -> l.equals("info string NNUE network loaded: 12121212-1212-1212-1212-121212121212"), 10));
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));
        engine.send("position startpos");
        engine.send("go depth 2");
        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 10));
        assertFalse(engine.history().contains(BUNDLED_LINE), engine.history().toString());
    }

    /** The command line keeps the recorded series, which are Classical's. A session measures its own evaluator. Both name it. */
    @Test
    void theBenchNamesItsEvaluatorAndTheCommandLineMeasuresClassicalUnlessToldOtherwise() throws Exception {
        for (String[] arguments : new String[][] {{"--bench", "1"}, {"--bench-raw", "1"}, {"--bench", "1", "--eval-type", "Classical"}}) {
            assertEquals("Classical", benchEvaluator(arguments));
        }
        assertEquals("NNUE (vex-own-1)", benchEvaluator("--bench", "1", "--eval-type", "NNUE"));
        engine = Engine.start();
        engine.send("bench 1");
        assertNotNull(engine.await(l -> l.contains("| evaluator NNUE (vex-own-1) |"), 30), engine.history().toString());
    }

    private String benchEvaluator(String... arguments) throws Exception {
        engine = Engine.start(arguments);
        assertTrue(engine.awaitExit(60), "the bench must finish");
        assertEquals(0, engine.exitValue(), engine.history().toString());
        String header = engine.history().stream().filter(l -> l.startsWith("Bench ")).findFirst().orElseThrow();
        return header.replaceAll(".*\\| evaluator (.*?) \\|.*", "$1");
    }

    /** The handshake and Classical do not touch the network, so a damaged jar can still be set to Classical. */
    @Test
    void withoutABundledNetworkTheHandshakeAndClassicalStillWork(@TempDir Path dir) throws Exception {
        engine = Engine.start(VECTOR_MODULE, classPathWithNetwork(dir, null));
        engine.send("uci");
        assertNotNull(engine.await(l -> l.equals("uciok"), 10));
        engine.send("setoption name EvalType value Classical");
        engine.send("isready");
        assertNotNull(engine.await(l -> l.equals("readyok"), 10));
        engine.send("position startpos");
        engine.send("go depth 2");
        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 10));
    }

    @Test
    void aChangedBundledNetworkEndsTheEngineWithBothChecksums(@TempDir Path dir) throws Exception {
        byte[] changed;
        try (var in = BundledNetwork.class.getClassLoader().getResourceAsStream(BundledNetwork.RESOURCE)) {
            changed = in.readAllBytes();
        }
        changed[changed.length - 100] ^= 1;
        engine = Engine.start(VECTOR_MODULE, classPathWithNetwork(dir, changed));
        engine.send("isready");

        assertTrue(engine.awaitExit(10), "engine must exit");
        assertEquals(2, engine.exitValue());
        assertTrue(engine.history().stream().anyMatch(l -> l.contains(BundledNetwork.sha256(changed))
                && l.contains(BundledNetwork.SHA256) && l.contains("set EvalType to Classical")), engine.history().toString());
        assertFalse(engine.history().contains("readyok"));
    }

    @Test
    void strictWithEmptyEvalFileExitsBeforeReadyok(@TempDir Path dir) throws Exception {
        engine = Engine.start(VECTOR_MODULE, classPathWithNetwork(dir, null));
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertStrictExit("EvalFile is not set");
    }

    @Test
    void strictWithMissingFileExitsBeforeReadyok(@TempDir Path dir) throws Exception {
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + dir.resolve("does-not-exist.nnue"));
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertStrictExit("cannot load EvalFile");
    }

    @Test
    void strictWithCorruptFileExitsBeforeReadyok(@TempDir Path dir) throws Exception {
        Path corrupt = dir.resolve("corrupt.nnue");
        Files.write(corrupt, new byte[]{1, 2, 3, 4, 5, 6, 7, 8});
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + corrupt);
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertStrictExit("cannot load EvalFile");
    }

    @Test
    void strictWithUnknownEvalTypeValueExitsBeforeReadyok() throws Exception {
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE2");
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertStrictExit("unknown EvalType value 'NNUE2'");
    }

    @Test
    void strictWithValidNetworkAnswersReadyokAndSearchesWithNnue(@TempDir Path dir) throws Exception {
        Path net = dir.resolve("tiny.nnue");
        writeTinyNnueFile(net, "11111111-1111-1111-1111-111111111111");
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + net);
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertNotNull(engine.await(l -> l.equals("info string NNUE network loaded: 11111111-1111-1111-1111-111111111111"), 5));
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));
        engine.send("position startpos");
        engine.send("go depth 2");
        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 10));
        assertFalse(engine.history().stream().anyMatch(l -> l.contains("falling back to Classical")));
    }

    @Test
    void strictBackstopAtGoWhenOptionsChangeAfterIsready(@TempDir Path dir) throws Exception {
        Path net = dir.resolve("tiny.nnue");
        writeTinyNnueFile(net, "22222222-2222-2222-2222-222222222222");
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + net);
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));

        engine.send("setoption name EvalFile value " + dir.resolve("gone.nnue"));
        engine.send("position startpos");
        engine.send("go depth 1");

        assertTrue(engine.awaitExit(5), "engine must end, not search");
        assertEquals(2, engine.exitValue());
        assertTrue(engine.history().stream().anyMatch(l -> l.startsWith("info string NNUE strict mode:")));
        assertTrue(engine.history().stream().noneMatch(l -> l.startsWith("bestmove ")), "no bestmove may be emitted");
    }

    @Test
    void strictWithClassicalIsUnaffected() throws Exception {
        engine = Engine.start();
        engine.send("setoption name StrictNnue value true");
        engine.send("setoption name EvalType value Classical");
        engine.send("setoption name EvalFile value /nonexistent/never-used.nnue");
        engine.send("isready");
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));
        engine.send("position startpos");
        engine.send("go depth 2");

        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 10));
    }

    /**
     * An explicit NNUE request never plays Classical in its place: a named network that is missing, unreadable, of the
     * wrong size or corrupt ends the engine with status 2 before any search, whatever StrictNnue says.
     */
    @Test
    void anExplicitNnueRequestWithAnUnusableFileExitsWhateverStrictNnueSays(@TempDir Path dir) throws Exception {
        Path corrupt = dir.resolve("corrupt.nnue");
        Files.write(corrupt, new byte[]{1, 2, 3, 4, 5, 6, 7, 8});
        Path valid = dir.resolve("valid.nnue");
        writeNnueFile(valid, "66666666-6666-6666-6666-666666666666", 256); // the width of a production network
        byte[] bytes = Files.readAllBytes(valid);
        List<Path> files = new ArrayList<>(List.of(dir.resolve("missing.nnue"), corrupt,
                Files.write(dir.resolve("empty.nnue"), new byte[0]),
                Files.createDirectory(dir.resolve("a-directory.nnue"))));
        for (int cut : new int[]{1, 2, 10, 100, 1000}) {
            Path wrongSize = dir.resolve("cut-" + cut + ".nnue");
            Files.write(wrongSize, java.util.Arrays.copyOf(bytes, bytes.length - cut));
            files.add(wrongSize);
        }
        Path longer = dir.resolve("longer.nnue");
        Files.write(longer, java.util.Arrays.copyOf(bytes, bytes.length + 10));
        files.add(longer);
        for (String strictSetting : new String[]{null, "false"}) {
            for (Path file : files) {
                String what = "StrictNnue=" + strictSetting + " " + file.getFileName();
                engine = Engine.start();
                if (strictSetting != null) {
                    engine.send("setoption name StrictNnue value " + strictSetting);
                }
                engine.send("setoption name EvalType value NNUE");
                engine.send("setoption name EvalFile value " + file);
                engine.send("position startpos");
                engine.send("go depth 1");

                assertTrue(engine.awaitExit(10), what + ": engine must exit");
                assertEquals(2, engine.exitValue(), what);
                assertTrue(engine.history().stream().anyMatch(l -> l.startsWith("info string NNUE") && l.contains("cannot load EvalFile")),
                        what + ": " + engine.history());
                assertTrue(engine.history().stream().noneMatch(l -> l.startsWith("bestmove ") || l.contains("falling back")),
                        what + ": " + engine.history());
                assertTrue(engine.history().stream().noneMatch(l -> l.endsWith(": null")),
                        what + ": the reason must say what failed, not null: " + engine.history());
                engine.close();
                engine = null;
            }
        }
    }

    /** The same request made on the command line, for the bench and for a session, ends the process before any search. */
    @Test
    void anExplicitNnueRequestOnTheCommandLineWithAMissingFileExits(@TempDir Path dir) throws Exception {
        String missing = dir.resolve("missing.nnue").toString();
        engine = Engine.start("--bench", "1", "--eval-type", "NNUE", "--eval-file", missing);
        assertTrue(engine.awaitExit(30), "the bench must exit");
        assertEquals(2, engine.exitValue(), engine.history().toString());
        assertTrue(engine.history().stream().anyMatch(l -> l.contains("cannot load EvalFile")), engine.history().toString());
        assertTrue(engine.history().stream().noneMatch(l -> l.contains("falling back") || l.startsWith("Nodes searched")),
                engine.history().toString());
        engine.close();

        engine = Engine.start("--eval-type", "NNUE", "--eval-file", missing);
        engine.send("position startpos");
        engine.send("go depth 1");
        assertTrue(engine.awaitExit(10), "the session must exit");
        assertEquals(2, engine.exitValue(), engine.history().toString());
        assertTrue(engine.history().stream().noneMatch(l -> l.startsWith("bestmove ")), engine.history().toString());
    }

    /** The command line reads the evaluator name as setoption does, so a lower case request is still an NNUE request. */
    @Test
    void aLowerCaseNnueRequestOnTheCommandLineIsStillAnNnueRequest(@TempDir Path dir) throws Exception {
        engine = Engine.start("--bench", "1", "--eval-type", "nnue", "--eval-file", dir.resolve("missing.nnue").toString());
        assertTrue(engine.awaitExit(30), "the bench must exit");
        assertEquals(2, engine.exitValue(), engine.history().toString());
        assertTrue(engine.history().stream().noneMatch(l -> l.startsWith("Nodes searched")), engine.history().toString());
    }

    /** EvalType=Classical never loads a network, so an EvalFile that names a missing file is inert for the bench too. */
    @Test
    void classicalWithAMissingEvalFileStillRuns(@TempDir Path dir) throws Exception {
        engine = Engine.start("--bench", "1", "--eval-type", "Classical", "--eval-file", dir.resolve("missing.nnue").toString());
        assertTrue(engine.awaitExit(60), "the bench must finish");
        assertEquals(0, engine.exitValue(), engine.history().toString());
        assertTrue(engine.history().stream().anyMatch(l -> l.startsWith("Nodes searched")), engine.history().toString());
    }

    /** NNUE without EvalFile needs the bundled network. A jar without it stops instead of playing Classical, also by default. */
    @Test
    void withoutABundledNetworkNnueWithoutEvalFileExitsInsteadOfPlayingClassical(@TempDir Path dir) throws Exception {
        String classPath = classPathWithNetwork(dir, null);
        for (boolean byDefault : new boolean[]{true, false}) {
            for (String command : new String[]{"isready", "go depth 2", "eval", "bench 1"}) {
                String what = command + (byDefault ? " by default" : " by request");
                engine = Engine.start(VECTOR_MODULE, classPath);
                if (!byDefault) {
                    engine.send("setoption name EvalType value NNUE");
                }
                engine.send(command);

                assertTrue(engine.awaitExit(10), what + ": engine must exit");
                assertEquals(2, engine.exitValue(), what);
                assertTrue(engine.history().stream().anyMatch(l -> l.startsWith("info string NNUE") && l.contains("no bundled network")
                        && l.contains("set EvalType to Classical")), what + ": " + engine.history());
                assertFalse(engine.history().contains("readyok"), what);
                assertFalse(engine.history().stream().anyMatch(l -> l.startsWith("bestmove ") || l.contains("falling back")), what);
                engine.close();
                engine = null;
            }
        }
    }

    /** The command-line bench reads the advertised default the same way as setoption does. */
    @Test
    void theCommandLineBenchReadsTheEmptyMarkerAsTheBundledNetwork(@TempDir Path dir) throws Exception {
        engine = Engine.start(VECTOR_MODULE, classPathWithNetwork(dir, null), "--bench", "1", "--eval-type", "NNUE", "--eval-file", "<empty>");

        assertTrue(engine.awaitExit(30), "engine must exit");
        assertEquals(2, engine.exitValue(), engine.history().toString());
        assertTrue(engine.history().stream().anyMatch(l -> l.contains("no bundled network")), engine.history().toString());
        assertFalse(engine.history().stream().anyMatch(l -> l.contains("falling back") || l.startsWith("Nodes searched")),
                engine.history().toString());
    }

    /** GUIs often send the advertised default literally. It must not become a missing file that falls back. */
    @Test
    void theAdvertisedEmptyDefaultAlsoMeansTheBundledNetwork(@TempDir Path dir) throws Exception {
        engine = Engine.start(VECTOR_MODULE, classPathWithNetwork(dir, null));
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value <empty>");
        engine.send("isready");

        assertTrue(engine.awaitExit(10), "engine must exit");
        assertEquals(2, engine.exitValue());
        assertTrue(engine.history().stream().anyMatch(l -> l.contains("no bundled network")), engine.history().toString());
        assertFalse(engine.history().stream().anyMatch(l -> l.contains("falling back")));
    }

    /** A GUI clears EvalFile by sending "value" with nothing after it. The old path must go, not stay in force. */
    @Test
    void anEvalFileValueWithNothingAfterItClearsTheOptionToTheBundledNetwork(@TempDir Path dir) throws Exception {
        String stale = dir.resolve("stale-choice.nnue").toString();
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + stale);
        engine.send("setoption name EvalFile value");
        engine.send("isready");

        assertNotNull(engine.await(BUNDLED_LINE::equals, 10), engine.history().toString());
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));
        assertTrue(engine.history().stream().noneMatch(l -> l.contains("stale-choice")), engine.history().toString());
    }

    @Test
    void aNamedNetworkPrintsItsChecksum(@TempDir Path dir) throws Exception {
        Path net = dir.resolve("tiny.nnue");
        writeTinyNnueFile(net, "55555555-5555-5555-5555-555555555555");
        String sha = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(net)));
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + net);
        engine.send("position startpos");
        engine.send("go depth 2");

        assertNotNull(engine.await(l -> l.equals("info string NNUE network sha256 " + sha), 10));
        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 10));
    }

    @Test
    void strictIsOrderIndependent(@TempDir Path dir) throws Exception {
        engine = Engine.start();
        engine.send("setoption name StrictNnue value true");
        engine.send("setoption name EvalFile value " + dir.resolve("none.nnue"));
        engine.send("setoption name EvalType value NNUE");
        engine.send("isready");
        assertStrictExit("cannot load EvalFile");
    }

    @Test
    void strictAlsoGuardsEvalNnueAndBenchWithoutAnIsready(@TempDir Path dir) throws Exception {
        for (String command : new String[]{"eval", "nnue features", "bench 1"}) {
            engine = Engine.start();
            engine.send("setoption name EvalType value NNUE");
            engine.send("setoption name EvalFile value " + dir.resolve("none.nnue"));
            engine.send("setoption name StrictNnue value true");
            engine.send(command);

            assertTrue(engine.awaitExit(10), command + ": engine must exit");
            assertEquals(2, engine.exitValue(), command);
            assertTrue(engine.history().stream().anyMatch(l -> l.startsWith("info string NNUE strict mode:")), command);
            engine.close();
        }
    }

    @Test
    void strictTreatsAnyCaseOfNnueAsARequestForNnue(@TempDir Path dir) throws Exception {
        engine = Engine.start();
        engine.send("setoption name EvalType value nnue");
        engine.send("setoption name EvalFile value " + dir.resolve("none.nnue"));
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertStrictExit("cannot load EvalFile");
    }

    @Test
    void strictLoadedLineIsPrintedAtIsreadyNotAtFirstGo(@TempDir Path dir) throws Exception {
        Path net = dir.resolve("tiny.nnue");
        writeTinyNnueFile(net, "33333333-3333-3333-3333-333333333333");
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + net);
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertNotNull(engine.await(l -> l.equals("info string NNUE network loaded: 33333333-3333-3333-3333-333333333333"), 5));
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));
    }

    /** The engine only knows what it is told: a misspelled option name is ignored under the UCI rules. */
    @Test
    void misspelledOptionNameIsOutOfScopeForTheEngine() throws Exception {
        engine = Engine.start();
        engine.send("setoption name StrictNnue value true");
        engine.send("setoption name Evaltype2 value NNUE");
        engine.send("isready");
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));
        engine.send("position startpos");
        engine.send("go depth 2");

        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 10), "the default plays on, which is why launchers must verify options");
    }

    @Test
    void strictWithValidWideNetworkAnswersReadyokAndSearchesWithNnue(@TempDir Path dir) throws Exception {
        for (int width : new int[]{256, 264}) {
            Path net = dir.resolve("wide-" + width + ".nnue");
            String uuid = "44444444-4444-4444-4444-444444440" + width;
            writeNnueFile(net, uuid, width);
            engine = Engine.start();
            engine.send("setoption name EvalType value NNUE");
            engine.send("setoption name EvalFile value " + net);
            engine.send("setoption name StrictNnue value true");
            engine.send("isready");

            assertNotNull(engine.await(l -> l.equals("info string NNUE network loaded: " + uuid), 5), "width=" + width);
            assertNotNull(engine.await(l -> l.equals("readyok"), 5), "width=" + width);
            engine.send("position startpos");
            engine.send("go depth 2");
            assertNotNull(engine.await(l -> l.startsWith("bestmove "), 15), "width=" + width);
            assertFalse(engine.history().stream().anyMatch(l -> l.contains("falling back to Classical")),
                    "width=" + width);
            engine.close();
            engine = null;
        }
    }

    /** A valid version 2 file with eight buckets and the squared activation loads under StrictNnue and is reported. */
    @Test
    void strictWithValidVersion2NetworkLoadsAndReportsUuidAndChecksum(@TempDir Path dir) throws Exception {
        Path net = dir.resolve("v2.nnue");
        String uuid = "77777777-7777-7777-7777-777777777777";
        writeNnueFileV2(net, uuid, 256, 1, 8, 0);
        String sha = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(net)));
        engine = Engine.start();
        engine.send("setoption name EvalType value NNUE");
        engine.send("setoption name EvalFile value " + net);
        engine.send("setoption name StrictNnue value true");
        engine.send("isready");

        assertNotNull(engine.await(l -> l.equals("info string NNUE network loaded: " + uuid), 5));
        assertNotNull(engine.await(l -> l.equals("readyok"), 5));
        engine.send("position startpos");
        engine.send("go depth 2");
        assertNotNull(engine.await(l -> l.startsWith("bestmove "), 15));
        // The checksum line is printed while the network loads, so it may precede the lines awaited above.
        assertTrue(engine.history().contains("info string NNUE network sha256 " + sha), engine.history().toString());
        assertFalse(engine.history().stream().anyMatch(l -> l.contains("falling back to Classical")));
    }

    /** A malformed version 2 file ends the process the way a malformed version 1 file does: unknown activation, truncated. */
    @Test
    void strictWithMalformedVersion2FilesExitsBeforeReadyok(@TempDir Path dir) throws Exception {
        Path unknownActivation = dir.resolve("activation-2.nnue");
        writeNnueFileV2(unknownActivation, "88888888-8888-8888-8888-888888888888", 8, 2, 8, 0);
        Path truncated = dir.resolve("truncated.nnue");
        writeNnueFileV2(truncated, "99999999-9999-9999-9999-999999999999", 8, 1, 8, 1);
        Path badBuckets = dir.resolve("buckets-3.nnue");
        writeNnueFileV2(badBuckets, "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", 8, 1, 3, 0);
        for (Path file : new Path[] {unknownActivation, truncated, badBuckets}) {
            engine = Engine.start();
            engine.send("setoption name EvalType value NNUE");
            engine.send("setoption name EvalFile value " + file);
            engine.send("setoption name StrictNnue value true");
            engine.send("isready");

            assertStrictExit("cannot load EvalFile");
            engine.close();
            engine = null;
        }
    }

    /**
     * Version 2 file with deterministic nonzero weights. {@code activation} and {@code buckets} are written as given,
     * so a malformed header can be made. {@code dropBytes} cuts that many bytes off the end.
     */
    private static void writeNnueFileV2(Path path, String uuid, int width, int activation, int buckets,
                                        int dropBytes) throws IOException {
        java.io.ByteArrayOutputStream bytes = new java.io.ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeBytes("VNUE");
            out.writeInt(2);
            out.writeInt(1);
            out.writeInt(1);
            out.writeInt(width);
            out.writeInt(1);
            out.writeInt(255);
            out.writeInt(64);
            out.writeInt(400);
            out.writeInt(activation);
            out.writeInt(buckets);
            out.writeUTF(uuid);
            out.writeUTF("test-commit");
            out.writeLong(0L);
            for (int i = 0; i < 768 * width; i++) {
                out.writeShort((i % 13) - 6);
            }
            for (int i = 0; i < width; i++) {
                out.writeShort((i % 7) - 3);
            }
            int bucketCount = Math.max(buckets, 1);
            for (int i = 0; i < bucketCount * 2 * width; i++) {
                out.writeShort((i % 11) - 5);
            }
            for (int b = 0; b < bucketCount; b++) {
                out.writeInt(10 * b - 30);
            }
        }
        byte[] all = bytes.toByteArray();
        Files.write(path, java.util.Arrays.copyOf(all, all.length - dropBytes));
    }

    private void assertStrictExit(String reasonFragment) throws Exception {
        assertTrue(engine.awaitExit(5), "engine must exit within 5 seconds");
        assertEquals(2, engine.exitValue());
        List<String> strictLines = engine.history().stream().filter(l -> l.startsWith("info string NNUE strict mode:")).toList();
        assertEquals(1, strictLines.size(), engine.history().toString());
        assertTrue(strictLines.get(0).contains(reasonFragment), strictLines.get(0));
        assertFalse(engine.history().contains("readyok"), "readyok must not be sent");
        assertNull(engine.history().stream().filter(l -> l.startsWith("bestmove ")).findFirst().orElse(null));
    }

    /** The class path of this build with {@code network} in the place of the bundled one, or without any when it is null. */
    private static String classPathWithNetwork(Path dir, byte[] network) throws Exception {
        Path classes = Path.of(UciApplication.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        Path copy = dir.resolve("classes");
        try (Stream<Path> files = Files.walk(classes)) {
            for (Path file : files.filter(Files::isRegularFile).toList()) {
                Path target = copy.resolve(classes.relativize(file));
                Files.createDirectories(target.getParent());
                Files.copy(file, target);
            }
        }
        Path bundled = copy.resolve(BundledNetwork.RESOURCE);
        Files.delete(bundled); // fails when this build did not put the network there
        if (network != null) {
            Files.write(bundled, network);
        }
        String classPath = System.getProperty("java.class.path");
        String changed = Arrays.stream(classPath.split(Pattern.quote(File.pathSeparator)))
                .map(entry -> Path.of(entry).toAbsolutePath().equals(classes) ? copy.toString() : entry)
                .collect(Collectors.joining(File.pathSeparator));
        assertFalse(changed.equals(classPath), classes + " is not on the class path " + classPath);
        return changed;
    }

    private static final class Engine {
        private final Process process;
        private final BufferedWriter in;
        private final BlockingQueue<String> lines = new LinkedBlockingQueue<>();
        private final List<String> history = new CopyOnWriteArrayList<>();

        private Engine(Process process) {
            this.process = process;
            this.in = new BufferedWriter(new OutputStreamWriter(process.getOutputStream(), StandardCharsets.UTF_8));
            Thread reader = new Thread(() -> {
                try (BufferedReader out = new BufferedReader(new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = out.readLine()) != null) {
                        history.add(line.trim());
                        lines.offer(line.trim());
                    }
                } catch (IOException ignored) {
                    // the process ending closes the stream
                }
            }, "strict-nnue-test-reader");
            reader.setDaemon(true);
            reader.start();
        }

        static Engine start(String... programArgs) throws IOException {
            return start(VECTOR_MODULE, System.getProperty("java.class.path"), programArgs);
        }

        static Engine start(List<String> jvmArgs, String classPath, String... programArgs) throws IOException {
            String javaBinary = System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("win") ? "java.exe" : "java";
            List<String> command = new ArrayList<>(List.of(
                    Path.of(System.getProperty("java.home"), "bin", javaBinary).toString()));
            command.addAll(jvmArgs);
            command.addAll(List.of("-cp", classPath, "coeusyk.game.chess.uci.UciApplication"));
            command.addAll(List.of(programArgs));
            ProcessBuilder builder = new ProcessBuilder(command);
            builder.redirectError(ProcessBuilder.Redirect.DISCARD);
            return new Engine(builder.start());
        }

        void send(String command) throws IOException {
            in.write(command);
            in.newLine();
            in.flush();
        }

        String await(Predicate<String> predicate, int seconds) throws InterruptedException {
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(seconds);
            while (System.nanoTime() < deadline) {
                String line = lines.poll(100, TimeUnit.MILLISECONDS);
                if (line != null && predicate.test(line)) {
                    return line;
                }
            }
            return null;
        }

        boolean awaitExit(int seconds) throws InterruptedException {
            boolean exited = process.waitFor(seconds, TimeUnit.SECONDS);
            // Let the reader drain what the process wrote before it ended.
            Thread.sleep(100);
            return exited;
        }

        int exitValue() {
            return process.exitValue();
        }

        List<String> history() {
            return history;
        }

        void close() {
            process.destroyForcibly();
        }
    }
}
