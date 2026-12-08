package coeusyk.game.chess.core.selfplay;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** A bad {@code vex.*} search switch stops self-play generation at startup, before any argument is read. */
class SelfPlayCliSearchSwitchesTest {

    @Test
    void anUnknownSearchSwitchKeyStopsTheProcessWithStatusTwo() throws Exception {
        String javaBinary = System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("win") ? "java.exe" : "java";
        ProcessBuilder builder = new ProcessBuilder(
                Path.of(System.getProperty("java.home"), "bin", javaBinary).toString(),
                "-Dvex.off=lmr,notakey", "--add-modules", "jdk.incubator.vector",
                "-cp", System.getProperty("java.class.path"), "coeusyk.game.chess.core.selfplay.SelfPlayCli");
        builder.redirectErrorStream(true);
        Process process = builder.start();
        process.getOutputStream().close();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        assertTrue(process.waitFor(60, TimeUnit.SECONDS), "process did not exit");
        assertEquals(2, process.exitValue(), output);
        assertTrue(output.contains("notakey"), output);
    }
}
