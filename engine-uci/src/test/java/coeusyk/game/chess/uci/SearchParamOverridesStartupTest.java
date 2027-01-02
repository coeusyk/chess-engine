package coeusyk.game.chess.uci;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The engine level half of the search parameter overrides (#409): a bad search key or value in the {@code --param-overrides}
 * file ends the process with status 2 and an error that names it, a valid one is echoed with the keys that differ from
 * production, and the {@code uci} reply does not change. Each case is a fresh JVM, because the behavior under test is startup.
 */
class SearchParamOverridesStartupTest {

    private record Run(int exit, List<String> stdout, String stderr) {}

    @TempDir
    Path dir;

    private Run run(String overrides) throws Exception {
        return run(List.of(), overrides);
    }

    private Run run(List<String> vmOptions, String overrides, String... arguments) throws Exception {
        String javaBinary = System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("win") ? "java.exe" : "java";
        List<String> command = new ArrayList<>();
        command.add(Path.of(System.getProperty("java.home"), "bin", javaBinary).toString());
        command.addAll(vmOptions);
        command.addAll(List.of("--add-modules", "jdk.incubator.vector", "-cp", System.getProperty("java.class.path"),
                "coeusyk.game.chess.uci.UciApplication"));
        if (overrides != null) {
            Path file = Files.writeString(dir.resolve("overrides.txt"), overrides);
            command.addAll(List.of("--param-overrides", file.toString()));
        }
        command.addAll(List.of(arguments));
        Path stderrFile = Files.createTempFile(dir, "stderr", ".txt");
        ProcessBuilder builder = new ProcessBuilder(command);
        builder.redirectError(stderrFile.toFile());
        Process process = builder.start();
        process.getOutputStream().write("uci\nquit\n".getBytes(StandardCharsets.UTF_8));
        process.getOutputStream().close();
        String stdout = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        assertTrue(process.waitFor(60, TimeUnit.SECONDS), "engine did not exit");
        return new Run(process.exitValue(), stdout.lines().map(String::trim).toList(), Files.readString(stderrFile));
    }

    @Test
    void aSearchKeyInTheFileIsAppliedAndEchoedAsOffProduction() throws Exception {
        Run r = run("RFP_MARGIN=120\nLMP_COUNT_1=2\n");
        assertEquals(0, r.exit(), r.stderr());
        assertTrue(r.stdout().contains("uciok"));
        assertTrue(r.stderr().contains("param-overrides applied: {RFP_MARGIN=120, LMP_COUNT_1=2}"), r.stderr());
        // LMP_COUNT_1=2 is the production value, so only RFP_MARGIN is off production.
        assertTrue(r.stderr().contains("search parameters off production: {RFP_MARGIN=120}"), r.stderr());
    }

    @Test
    void noSearchLineIsPrintedWhenEverySearchValueIsProduction() throws Exception {
        assertFalse(run("TEMPO=17\nRFP_MARGIN=80\n").stderr().contains("off production"));
        assertFalse(run(null).stderr().contains("off production"));
    }

    /** The default evaluator is the network, which does not read them, so a tuning run that forgets EvalType would be flat. */
    @Test
    void evaluationKeysAreNamedAsClassicalOnlyAndSearchKeysAreNot() throws Exception {
        String warning = "evaluation parameters belong to Classical";
        assertTrue(run("RFP_MARGIN=90\nTEMPO=18\n").stderr().contains(warning));
        assertFalse(run("RFP_MARGIN=90\nCONTEMPT_THRESHOLD=10\n").stderr().contains(warning));
        assertFalse(run(List.of(), "TEMPO=18\n", "--eval-type", "Classical").stderr().contains(warning));
        assertFalse(run(List.of(), "TEMPO=18\n", "--bench", "1").stderr().contains(warning), "the bench measures Classical");
        assertTrue(run(List.of(), "TEMPO=18\n", "--bench", "1", "--eval-type", "NNUE").stderr().contains(warning));
    }

    @Test
    void anOutOfRangeSearchValueStopsTheEngineAndNamesTheKey() throws Exception {
        Run r = run("RFP_MARGIN=0\n");
        assertEquals(2, r.exit());
        assertTrue(r.stderr().contains("error:") && r.stderr().contains("RFP_MARGIN"), r.stderr());
        assertFalse(r.stdout().contains("uciok"), "the engine must not start");
        Run deep = run("LMP_MAX_DEPTH=4\n");
        assertEquals(2, deep.exit());
        assertTrue(deep.stderr().contains("LMP_MAX_DEPTH"), deep.stderr());
    }

    @Test
    void anUnknownOrMalformedSearchKeyStopsTheEngineAndNamesIt() throws Exception {
        Run unknown = run("RFP_MARGN=90\n");
        assertEquals(2, unknown.exit());
        assertTrue(unknown.stderr().contains("RFP_MARGN"), unknown.stderr());
        Run malformed = run("RFP_MARGIN=ninety\n");
        assertEquals(2, malformed.exit());
        assertTrue(malformed.stderr().contains("RFP_MARGIN"), malformed.stderr());
    }

    @Test
    void aMovedKeyOfASwitchedOffFeatureStopsTheEngineAndNamesTheKeyAndTheSwitch() throws Exception {
        Run r = run(List.of("-Dvex.off=lmp"), "LMP_COUNT_1=4\n");
        assertEquals(2, r.exit());
        assertTrue(r.stderr().contains("error:") && r.stderr().contains("LMP_COUNT_1") && r.stderr().contains("lmp"), r.stderr());
        assertFalse(r.stdout().contains("uciok"), "the engine must not start");
        Run older = run(List.of("-Dvex.rfp=off"), "RFP_MARGIN=90\n");
        assertEquals(2, older.exit());
        assertTrue(older.stderr().contains("RFP_MARGIN") && older.stderr().contains("rfp"), older.stderr());
    }

    @Test
    void keysOfOtherFeaturesAndProductionValuesAreAcceptedWhileAFeatureIsOff() throws Exception {
        Run other = run(List.of("-Dvex.off=lmp"), "RFP_MARGIN=90\n");
        assertEquals(0, other.exit(), other.stderr());
        assertTrue(other.stderr().contains("search parameters off production: {RFP_MARGIN=90}"), other.stderr());
        // A key at its production value is not moved, so it is not flat in any way a tuner can pay for.
        assertEquals(0, run(List.of("-Dvex.off=lmp"), "LMP_COUNT_1=2\n").exit());
    }

    @Test
    void theUciReplyIsTheSameWithAndWithoutSearchOverrides() throws Exception {
        assertEquals(run(null).stdout(), run("RFP_MARGIN=120\nDELTA_MARGIN=100\n").stdout());
    }
}
