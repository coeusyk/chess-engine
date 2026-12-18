package coeusyk.game.chess.uci;

import coeusyk.game.chess.core.eval.nnue.NnueNetwork;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

/**
 * Empyrean I inside the jar. The file is not in the repository: the {@code bundled-network} profile of this module
 * copies it in at build time ({@code -Dvex.networkDir=DIR}), so a plain build has no network. Its bytes must have the
 * SHA-256 below, which is the network the qualification measured.
 */
final class BundledNetwork {

    static final String RESOURCE = "nnue/empyrean-1.nnue";
    static final String SHA256 = "490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748";

    private BundledNetwork() {}

    static NnueNetwork load() throws IOException {
        return load(BundledNetwork.class.getClassLoader().getResourceAsStream(RESOURCE), SHA256);
    }

    /** {@code in} is null when the jar holds no network. */
    static NnueNetwork load(InputStream in, String expectedSha256) throws IOException {
        if (in == null) {
            throw new IOException("this jar has no bundled network (" + RESOURCE + ")");
        }
        byte[] bytes;
        try (in) {
            bytes = in.readAllBytes();
        }
        String actual = sha256(bytes);
        if (!actual.equals(expectedSha256)) {
            throw new IOException("the bundled network " + RESOURCE + " has SHA-256 " + actual + ", expected " + expectedSha256);
        }
        return NnueNetwork.load(new ByteArrayInputStream(bytes));
    }

    static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("every Java platform has SHA-256", e);
        }
    }
}
