package coeusyk.game.chess.uci;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The engine level half of the search switches: a bad {@code vex.*} property ends the process with status 2 and an error
 * that names it, and a switch that is off is echoed so a match log shows what ran. Each case is a fresh JVM, because
 * the behavior under test is the startup.
 */
class SearchSwitchesStartupTest {

    private record Run(int exit, List<String> stdout, String stderr) {}

    /** Starts the engine with the given VM options and arguments, sends {@code stdin}, and returns what it printed. */
    private static Run run(List<String> vmOptions, List<String> args, String stdin) throws Exception {
        String javaBinary = System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("win") ? "java.exe" : "java";
        List<String> command = new ArrayList<>();
        command.add(Path.of(System.getProperty("java.home"), "bin", javaBinary).toString());
        command.addAll(vmOptions);
        command.addAll(List.of("--add-modules", "jdk.incubator.vector", "-cp", System.getProperty("java.class.path"),
                "coeusyk.game.chess.uci.UciApplication"));
        command.addAll(args);
        Path stderrFile = java.nio.file.Files.createTempFile("vex-switches-stderr", ".txt");
        try {
            ProcessBuilder builder = new ProcessBuilder(command);
            builder.redirectError(stderrFile.toFile());
            Process process = builder.start();
            process.getOutputStream().write(stdin.getBytes(StandardCharsets.UTF_8));
            process.getOutputStream().close();
            String stdout = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            assertTrue(process.waitFor(60, TimeUnit.SECONDS), "engine did not exit");
            return new Run(process.exitValue(), stdout.lines().map(String::trim).toList(),
                    java.nio.file.Files.readString(stderrFile));
        } finally {
            java.nio.file.Files.deleteIfExists(stderrFile);
        }
    }

    private static Run uci(String... vmOptions) throws Exception {
        return run(List.of(vmOptions), List.of(), "uci\nquit\n");
    }

    @Test
    void theDefaultUciReplyHasNoSwitchLine() throws Exception {
        Run r = uci();
        assertEquals(0, r.exit());
        assertTrue(r.stdout().contains("uciok"));
        assertTrue(r.stdout().stream().noneMatch(l -> l.contains("search switches")), r.stdout().toString());
    }

    @Test
    void aSwitchThatIsOffIsEchoedBeforeUciok() throws Exception {
        Run r = uci("-Dvex.off=lmr,nmp", "-Dvex.rfp=off");
        assertEquals(0, r.exit());
        int echo = r.stdout().indexOf("info string search switches off: nmp,rfp,lmr");
        assertTrue(echo >= 0, r.stdout().toString());
        assertTrue(echo < r.stdout().indexOf("uciok"));
    }

    @Test
    void anUnknownKeyStopsTheEngineAndNamesIt() throws Exception {
        Run r = uci("-Dvex.off=lmr,bogus");
        assertEquals(2, r.exit());
        assertTrue(r.stderr().contains("error:") && r.stderr().contains("'bogus'"), r.stderr());
        assertFalse(r.stdout().contains("uciok"), "the engine must not start");
    }

    @Test
    void aMistypedPropertyNameStopsTheEngineAndNamesIt() throws Exception {
        Run r = uci("-Dvex.of=lmr");
        assertEquals(2, r.exit());
        assertTrue(r.stderr().contains("-Dvex.of"), r.stderr());
        assertFalse(r.stdout().contains("uciok"));
    }

    @Test
    void aValueThatIsNotOnOrOffStopsTheEngine() throws Exception {
        Run r = uci("-Dvex.lmp=maybe");
        assertEquals(2, r.exit());
        assertTrue(r.stderr().contains("-Dvex.lmp"), r.stderr());
    }

    @Test
    void benchRefusesABadKeyAndEchoesAGoodOneFirst() throws Exception {
        Run bad = run(List.of("-Dvex.off=nope"), List.of("--bench", "1"), "");
        assertEquals(2, bad.exit());
        assertTrue(bad.stderr().contains("'nope'"), bad.stderr());
        assertTrue(bad.stdout().isEmpty() || bad.stdout().stream().noneMatch(l -> l.contains("nodes")), bad.stdout().toString());

        Run good = run(List.of("-Dvex.off=lmp,futility"), List.of("--bench", "1"), "");
        assertEquals(0, good.exit());
        assertEquals("info string search switches off: futility,lmp", good.stdout().get(0));
    }
}
