package coeusyk.game.chess;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** A bad {@code vex.*} search switch stops the REST server at startup, before Spring starts. */
class ChessEngineApplicationSearchSwitchesTests {

    @Test
    void aMistypedSearchSwitchPropertyStopsTheProcessWithStatusTwo() throws Exception {
        String javaBinary = System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("win") ? "java.exe" : "java";
        ProcessBuilder builder = new ProcessBuilder(
                Path.of(System.getProperty("java.home"), "bin", javaBinary).toString(),
                "-Dvex.of=lmr", "--add-modules", "jdk.incubator.vector",
                "-cp", System.getProperty("java.class.path"), "coeusyk.game.chess.ChessEngineApplication");
        builder.redirectErrorStream(true);
        Process process = builder.start();
        process.getOutputStream().close();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        assertTrue(process.waitFor(60, TimeUnit.SECONDS), "process did not exit");
        assertEquals(2, process.exitValue(), output);
        assertTrue(output.contains("vex.of"), output);
    }
}
