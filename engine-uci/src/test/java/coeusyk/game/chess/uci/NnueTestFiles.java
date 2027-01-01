package coeusyk.game.chess.uci;

import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** Writes small valid network files for the UCI tests. */
final class NnueTestFiles {

    private NnueTestFiles() {
    }

    /** Minimal valid file in NnueNetwork's documented binary format — see NnueNetwork's Javadoc. */
    static void writeTinyNnueFile(Path path, String uuid) throws IOException {
        writeNnueFile(path, uuid, 4);
    }

    /** Valid network file with deterministic nonzero weights across any hidden width (SIMD widths included). */
    static void writeNnueFile(Path path, String uuid, int width) throws IOException {
        try (DataOutputStream out = new DataOutputStream(Files.newOutputStream(path))) {
            out.writeBytes("VNUE");
            out.writeInt(1); // formatVersion
            out.writeInt(1); // architectureId
            out.writeInt(1); // featureSetId
            out.writeInt(width);
            out.writeInt(1); // quantVersion
            out.writeInt(127); // qa
            out.writeInt(64);  // qb
            out.writeInt(400); // outputScale
            out.writeUTF(uuid);
            out.writeUTF("test-commit");
            out.writeLong(0L);
            for (int i = 0; i < 768 * width; i++) {
                out.writeShort((i % 13) - 6);
            }
            for (int i = 0; i < width; i++) {
                out.writeShort((i % 7) - 3);
            }
            for (int i = 0; i < 2 * width; i++) {
                out.writeShort((i % 11) - 5);
            }
            out.writeInt(0); // outputBias
        }
    }
}
