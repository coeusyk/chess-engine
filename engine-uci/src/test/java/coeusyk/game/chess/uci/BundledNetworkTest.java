package coeusyk.game.chess.uci;

import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The bundled network is used only when its bytes have the checksum the code expects. */
class BundledNetworkTest {

    private static final Path FIXTURE = Path.of("..", "engine-core", "src", "test", "resources", "nnue",
            "d6-export-fixture.nnue");

    @Test
    void theBuildChecksTheSameNetworkTheEngineChecks() throws Exception {
        // The bundled-network profile refuses any other file at build time with vex.networkSha256.
        String pom = Files.readString(Path.of("pom.xml"));
        java.util.regex.Matcher m = java.util.regex.Pattern
                .compile("<vex.networkSha256>([0-9a-f]{64})</vex.networkSha256>").matcher(pom);
        assertTrue(m.find(), "engine-uci/pom.xml has no vex.networkSha256");
        assertEquals(BundledNetwork.SHA256, m.group(1));
    }

    @Test
    void aNetworkWithTheExpectedChecksumLoads() throws Exception {
        byte[] bytes = Files.readAllBytes(FIXTURE);

        assertEquals("1ac3222e-0765-4c93-b3b3-5b2718e2d92b",
                BundledNetwork.load(new ByteArrayInputStream(bytes), sha256(bytes)).networkUuid());
    }

    @Test
    void oneChangedByteIsRefusedWithBothChecksums() throws Exception {
        byte[] bytes = Files.readAllBytes(FIXTURE);
        String expected = sha256(bytes);
        bytes[bytes.length - 100] ^= 1;

        IOException e = assertThrows(IOException.class,
                () -> BundledNetwork.load(new ByteArrayInputStream(bytes), expected));
        assertTrue(e.getMessage().contains(expected), e.getMessage());
        assertTrue(e.getMessage().contains(sha256(bytes)), e.getMessage());
    }

    @Test
    void aJarWithoutTheNetworkSaysSo() {
        IOException e = assertThrows(IOException.class, () -> BundledNetwork.load(null, "00"));
        assertTrue(e.getMessage().contains("no bundled network"), e.getMessage());
    }

    private static String sha256(byte[] bytes) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }
}
