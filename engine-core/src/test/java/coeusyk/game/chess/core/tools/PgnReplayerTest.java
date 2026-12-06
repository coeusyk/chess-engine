package coeusyk.game.chess.core.tools;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class PgnReplayerTest {

    @Test
    void replaysMixedManualCommentsVariationsAndSkipsMalformedWithoutLeaking(@TempDir Path tmp) throws Exception {
        String pgn = "\uFEFF"
                + "[Event \"Manual Bot\"]\n"
                + "[White \"Vex\"]\n"
                + "[Black \"Operator for 2500 bot\"]\n"
                + "[Result \"1/2-1/2\"]\n"
                + "[ECO \"B20\"]\n\n"
                + "1.e4 { +0.20/12 0.4s } 1...c5 { 2.1s } (1...e5 2.Nf3 { [Event \"Ignored\"] }) 2.Nf3 $1 d6 "
                + "3.Ng1 Nc6 { +M12/14 0.001s, White mates } 4.Nf3 Nb8 5.Ng1 Nc6 6.Nf3 Nb8 1/2-1/2\n\n"
                + "[Event \"Broken\"]\n"
                + "[White \"A\"]\n"
                + "[Black \"B\"]\n"
                + "[Result \"1-0\"]\n\n"
                + "1. e4 e5 2. Qh5 INVALIDMOVE 1-0\n";

        Path file = tmp.resolve("mixed.pgn");
        Files.writeString(file, pgn, StandardCharsets.UTF_8);

        ByteArrayOutputStream outBuf = new ByteArrayOutputStream();
        ByteArrayOutputStream errBuf = new ByteArrayOutputStream();
        PgnReplayer.run(file, new PrintStream(outBuf, true, StandardCharsets.UTF_8),
                new PrintStream(errBuf, true, StandardCharsets.UTF_8));

        String stdout = outBuf.toString(StandardCharsets.UTF_8);
        String stderr = errBuf.toString(StandardCharsets.UTF_8);

        assertTrue(stdout.startsWith("SCHEMA\tpgn-replayer/2"), "Expected v2 schema header");
        assertTrue(stderr.contains("SKIP\t2\t"), "Expected game 2 skip on stderr");
        assertFalse(stdout.contains("GAME\t2\t"), "Malformed game prefix must not leak to stdout");
        assertFalse(stdout.contains("PLY\t2\t"), "Malformed game plies must not leak to stdout");
        assertTrue(stdout.contains("GAME\t1\tVex\tOperator for 2500 bot\t1/2-1/2"), "Valid game 1 emitted");
        assertTrue(stdout.contains("\te2e4\t"), "UCI move expected for 1.e4");
        assertTrue(stdout.contains("\tcp\t20\t12\t0.4\t"), "CP annotation normalized cleanly");
        assertTrue(stdout.contains("\ttime_only\t\t\t2.1\t"), "Bare time annotation preserved explicitly");
        assertTrue(stdout.contains("\tmate\t+12\t14\t0.001\tWhite mates"), "Mate annotation parsed cleanly");
        assertTrue(stdout.contains("threefold"), "Board threefold repetition flag expected on third repeat");
    }

    @Test
    void parsesAnnotationsAcrossDialects() {
        PgnReplayer.Annotation neg = PgnReplayer.parseAnnotation("-0.63/17 15s");
        assertEquals("cp", neg.scoreKind());
        assertEquals("-63", neg.scoreVal());
        assertEquals("17", neg.depth());
        assertEquals("15", neg.timeS());

        PgnReplayer.Annotation rep = PgnReplayer.parseAnnotation(" 5.8s, Draw by 3-fold repetition ");
        assertEquals("time_only", rep.scoreKind());
        assertEquals("5.8", rep.timeS());
        assertEquals("Draw by 3-fold repetition", rep.commentNote());

        PgnReplayer.Annotation adj = PgnReplayer.parseAnnotation("+1.40/14 0.12s, White wins by adjudication");
        assertEquals("cp", adj.scoreKind());
        assertEquals("140", adj.scoreVal());
        assertEquals("White wins by adjudication", adj.commentNote());
    }
}
