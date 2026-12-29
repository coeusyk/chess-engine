package coeusyk.game.chess.core.syzygy;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

import java.io.File;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.net.URISyntaxException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

/**
 * The expected values are python-chess's (src/test/resources/syzygy/generate_expected.py). The committed tables cover
 * three pieces and KPvKP; the check against larger sets of tables runs when VEX_SYZYGY_PATH names their folders and
 * VEX_SYZYGY_EXPECTED a file the same script wrote for them.
 */
class SyzygyProbeTest {

    private static final int FAILED = SyzygyProbe.FAILED;
    private static final String KPVK_WIN = "4k3/8/8/8/8/4K3/4P3/8 w - - 0 1";
    private static final String KRVK_WIN = "8/8/8/4k3/8/8/8/R3K3 w - - 0 1";

    /** A position and its expected values; {@code dtz} is FAILED where it needs a table that is not there. */
    private record Row(String fen, int wdl, int dtz) {
    }

    private static List<Row> rows(Path file) throws IOException {
        List<Row> rows = new ArrayList<>();
        for (String line : Files.readAllLines(file)) {
            String[] field = line.split("\\|");
            rows.add(new Row(field[0], Integer.parseInt(field[1]),
                    field[2].equals("-") ? FAILED : Integer.parseInt(field[2])));
        }
        return rows;
    }

    private static Path fixtures() {
        try {
            return Path.of(SyzygyProbeTest.class.getResource("/syzygy/expected.txt").toURI()).getParent();
        } catch (URISyntaxException e) {
            throw new IllegalStateException(e);
        }
    }

    /**
     * A new folder under the build directory, which mvn clean removes. Not a {@code @TempDir}: a mapped table cannot be
     * deleted on Windows before it is collected.
     */
    private static Path scratch() throws IOException {
        return Files.createTempDirectory(fixtures().getParent().getParent(), "syzygy-");
    }

    private static Board searchBoard(String fen) {
        Board board = new Board(fen);
        board.setSearchMode(true);
        return board;
    }

    private static int wdl(SyzygyTables tables, String fen) {
        return new SyzygyProbe(tables).wdl(searchBoard(fen));
    }

    private static int dtz(SyzygyTables tables, String fen) {
        return new SyzygyProbe(tables).dtz(searchBoard(fen));
    }

    private static Path copy(Path folder, String table) throws IOException {
        Files.createDirectories(folder);
        return Files.copy(fixtures().resolve(table), folder.resolve(table));
    }

    @Test
    void agreesWithPythonChessAndRestoresTheBoard() throws IOException {
        SyzygyTables tables = SyzygyTables.open(fixtures().toString());
        assertEquals(4, tables.maxPieces());
        assertEquals(6, tables.wdlFiles());
        assertEquals(6, tables.dtzFiles());
        SyzygyProbe probe = new SyzygyProbe(tables);
        List<Row> rows = rows(fixtures().resolve("expected.txt"));
        assertTrue(rows.size() > 300, "expected.txt holds " + rows.size() + " positions");
        for (Row row : rows) {
            // Not in search mode, where the board also keeps the moves and the FENs it goes through.
            Board board = new Board(row.fen());
            String before = board.toFen();
            long hash = board.getZobristHash();
            int states = board.boardStates.size();
            assertEquals(row.wdl(), probe.wdl(board), row.fen());
            assertEquals(row.dtz(), probe.dtz(board), row.fen());
            assertEquals(before, board.toFen());
            assertEquals(hash, board.getZobristHash());
            assertEquals(states, board.boardStates.size());
            assertTrue(board.movesPlayed.isEmpty());
        }
    }

    @Test
    @EnabledIfEnvironmentVariable(named = "VEX_SYZYGY_PATH", matches = ".+")
    @EnabledIfEnvironmentVariable(named = "VEX_SYZYGY_EXPECTED", matches = ".+")
    void agreesWithPythonChessOnTheTablesOfTheEnvironment() throws IOException {
        SyzygyProbe probe = new SyzygyProbe(SyzygyTables.open(System.getenv("VEX_SYZYGY_PATH")));
        List<Row> rows = rows(Path.of(System.getenv("VEX_SYZYGY_EXPECTED")));
        List<String> wrong = new ArrayList<>();
        for (Row row : rows) {
            Board board = searchBoard(row.fen());
            int wdl = probe.wdl(board);
            // Without a table python-chess wanted, the other order of the moves here can still find the answer.
            int dtz = row.dtz() == FAILED ? FAILED : probe.dtz(board);
            if (wdl != row.wdl() || dtz != row.dtz()) wrong.add(row.fen() + " wdl " + wdl + " dtz " + dtz);
        }
        assertTrue(wrong.isEmpty(), wrong.size() + " of " + rows.size() + " differ: "
                + wrong.subList(0, Math.min(10, wrong.size())));
    }

    @Test
    void aMissingTableFailsAndIsNeverADraw() throws IOException {
        Path folder = scratch();
        copy(folder, "KPvKP.rtbw");
        SyzygyTables tables = SyzygyTables.open(folder.toString());
        assertEquals(4, tables.maxPieces());
        assertEquals(0, tables.dtzFiles());
        // No table of its own material.
        assertEquals(FAILED, wdl(tables, KRVK_WIN));
        assertEquals(FAILED, dtz(tables, KRVK_WIN));
        // No table for the position after the capture.
        assertEquals(FAILED, wdl(tables, "7k/8/8/3p4/4P3/8/8/K7 w - - 0 1"));
        // WDL without DTZ.
        String blocked = "8/8/8/3p4/3P4/8/1k6/6K1 w - - 0 1";
        assertEquals(0, wdl(tables, blocked));
        copy(folder, "KRvK.rtbw");
        tables = SyzygyTables.open(folder.toString());
        assertEquals(2, wdl(tables, KRVK_WIN));
        assertEquals(FAILED, dtz(tables, KRVK_WIN));
    }

    @Test
    void foldersAreSearchedTogether() throws IOException {
        Path folder = scratch();
        copy(folder.resolve("wdl"), "KRvK.rtbw");
        copy(folder.resolve("dtz"), "KRvK.rtbz");
        SyzygyTables tables = SyzygyTables.open(folder.resolve("none") + File.pathSeparator + folder.resolve("wdl")
                + File.pathSeparator + folder.resolve("dtz"));
        assertEquals(1, tables.wdlFiles());
        assertEquals(1, tables.dtzFiles());
        assertEquals(2, wdl(tables, KRVK_WIN));
        assertEquals(27, dtz(tables, KRVK_WIN));
    }

    @Test
    void anEmptyOrAbsentFolderHasNothingToProbe() throws IOException {
        Path folder = scratch();
        for (String path : new String[] { folder.toString(), folder.resolve("absent").toString(), "", "<empty>" }) {
            SyzygyTables tables = SyzygyTables.open(path);
            assertEquals(0, tables.maxPieces(), path);
            assertEquals(0, tables.wdlFiles(), path);
            assertEquals(0, tables.dtzFiles(), path);
            assertEquals(FAILED, wdl(tables, KPVK_WIN), path);
            assertEquals(FAILED, wdl(tables, "4k3/8/8/8/8/8/8/4K3 w - - 0 1"), path);
        }
    }

    @Test
    void castlingRightsAndTooManyPiecesAreRefused() {
        SyzygyTables tables = SyzygyTables.open(fixtures().toString());
        assertEquals(2, wdl(tables, "4k3/8/8/8/8/8/8/R3K3 w - - 0 1"));
        assertEquals(FAILED, wdl(tables, "4k3/8/8/8/8/8/8/R3K3 w Q - 0 1"));
        assertEquals(FAILED, dtz(tables, "4k3/8/8/8/8/8/8/R3K3 w Q - 0 1"));
        assertEquals(FAILED, wdl(tables, "4k3/8/8/8/8/8/3PPP2/4K3 w - - 0 1"));
        assertEquals(FAILED, wdl(tables, "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w - - 0 1"));
    }

    @Test
    void theHalfmoveClockIsIgnored() {
        SyzygyTables tables = SyzygyTables.open(fixtures().toString());
        assertEquals(2, wdl(tables, "8/8/8/4k3/8/8/8/R3K3 w - - 99 80"));
        assertEquals(27, dtz(tables, "8/8/8/4k3/8/8/8/R3K3 w - - 99 80"));
    }

    @Test
    void anEmptyTruncatedOrForeignFileMakesItsTableUnavailable() throws IOException {
        byte[] whole = Files.readAllBytes(fixtures().resolve("KPvK.rtbw"));
        byte[] wrongMagic = whole.clone();
        wrongMagic[0] ^= 1;
        byte[] foreign = new byte[whole.length];
        new Random(1).nextBytes(foreign);
        List<byte[]> contents = List.of(
                new byte[0],
                Arrays.copyOf(whole, 100), // not the size of a table
                Arrays.copyOf(whole, whole.length - 64), // the size of one, but shorter than the header says
                Arrays.copyOf(whole, 80),
                wrongMagic,
                foreign);
        for (byte[] content : contents) {
            Path folder = scratch();
            copy(folder, "KRvK.rtbw");
            Files.write(folder.resolve("KPvK.rtbw"), content);
            SyzygyTables tables = SyzygyTables.open(folder.toString());
            assertEquals(FAILED, wdl(tables, KPVK_WIN), content.length + " bytes");
            assertEquals(FAILED, wdl(tables, KPVK_WIN), "a second probe, " + content.length + " bytes");
            assertEquals(2, wdl(tables, KRVK_WIN), "the other tables still answer");
        }
    }

    /** A table that is rewritten in place, or whose disk fails, must not end the search thread with an InternalError. */
    @Test
    void aFileCutShortAfterItWasOpenedFails() throws IOException {
        Path folder = scratch();
        Path file = copy(folder, "KPvKP.rtbw");
        SyzygyTables tables = SyzygyTables.open(folder.toString());
        String blocked = "8/8/8/3p4/3P4/8/1k6/6K1 w - - 0 1";
        assertEquals(0, wdl(tables, blocked));
        try (FileChannel channel = FileChannel.open(file, StandardOpenOption.WRITE)) {
            channel.truncate(0);
        } catch (IOException mapped) {
            assumeTrue(false, "Windows does not let a mapped file be cut short");
        }
        // Often enough to run compiled as well, where the virtual machine reports the fault in another way.
        SyzygyProbe probe = new SyzygyProbe(tables);
        Board board = searchBoard(blocked);
        for (int i = 0; i < 20_000; i++) assertEquals(FAILED, probe.wdl(board));
    }

    /** A sound header over damaged data gives some value or none, never an exception. */
    @Test
    void damagedContentsNeverThrow() throws IOException {
        Path folder = scratch();
        byte[] wdlFile = Files.readAllBytes(fixtures().resolve("KPvK.rtbw"));
        byte[] dtzFile = Files.readAllBytes(fixtures().resolve("KPvK.rtbz"));
        copy(folder, "KQvK.rtbw");
        copy(folder, "KRvK.rtbw");
        copy(folder, "KBvK.rtbw");
        copy(folder, "KNvK.rtbw");
        List<Row> rows = rows(fixtures().resolve("expected.txt")).stream()
                .filter(row -> row.fen().split(" ")[0].chars().filter(c -> c == 'P' || c == 'p').count() == 1)
                .toList();
        assertTrue(rows.size() > 30);
        Random random = new Random(524);
        for (int trial = 0; trial < 300; trial++) {
            byte[] wdlDamaged = wdlFile.clone();
            byte[] dtzDamaged = dtzFile.clone();
            for (int i = 0; i < 4; i++) {
                // Mostly in the headers, where one byte steers the whole decoder.
                wdlDamaged[random.nextInt(i < 3 ? 600 : wdlDamaged.length)] ^= (byte) (1 << random.nextInt(8));
                dtzDamaged[random.nextInt(i < 3 ? 600 : dtzDamaged.length)] ^= (byte) (1 << random.nextInt(8));
            }
            // A new folder each time: a mapped file cannot be rewritten on every system either.
            Path damaged = Files.createDirectory(folder.resolve("trial" + trial));
            Files.write(damaged.resolve("KPvK.rtbw"), wdlDamaged);
            Files.write(damaged.resolve("KPvK.rtbz"), dtzDamaged);
            SyzygyProbe probe = new SyzygyProbe(SyzygyTables.open(damaged + File.pathSeparator + folder));
            for (Row row : rows) {
                Board board = searchBoard(row.fen());
                String before = board.toFen();
                probe.dtz(board);
                assertEquals(before, board.toFen());
            }
        }
    }

    /**
     * Without the en passant right this is stalemate, so the table says draw; with it the capture is the only move and
     * loses. No table of three or four pieces can show it, so the two tables here are written by hand, every entry of
     * each the same.
     */
    @Test
    void aWideDistanceMapReadsLikeANarrowOne() throws IOException {
        // wide/KPvKP.rtbz has the 8 bit distance maps of KPvKP.rtbz rewritten as 16 bit maps. No table of five pieces or
        // fewer has one of its own.
        Path folder = scratch();
        for (String table : new String[] {"KPvK.rtbw", "KPvK.rtbz", "KQvK.rtbw", "KQvK.rtbz", "KRvK.rtbw", "KRvK.rtbz",
                "KBvK.rtbw", "KBvK.rtbz", "KNvK.rtbw", "KNvK.rtbz", "KPvKP.rtbw"}) copy(folder, table);
        Files.copy(fixtures().resolve("wide/KPvKP.rtbz"), folder.resolve("KPvKP.rtbz"));
        SyzygyTables tables = SyzygyTables.open(folder.toString());
        int distances = 0;
        for (Row row : rows(fixtures().resolve("expected.txt"))) {
            assertEquals(row.dtz(), dtz(tables, row.fen()), row.fen());
            if (row.dtz() != FAILED && Math.abs(row.dtz()) > 1) distances++;
        }
        assertTrue(distances > 50, "only " + distances + " distances");
    }

    @Test
    void aCursedWinAndABlessedLossLieBehindTheFiftyMoves() throws IOException {
        // Black's only move captures into KRvKP, whose value here is a cursed win or a blessed loss for the side to move.
        String forced = "8/8/8/8/6Pp/5K1k/4R3/8 b - g3 0 1";
        for (int value : new int[] {1, -1}) {
            Path folder = scratch();
            writeConstantTable(folder.resolve("KRPvKP.rtbw"), 0, 1, 9, 6, 4, 14);
            writeConstantTable(folder.resolve("KRvKP.rtbw"), value, 9, 6, 4, 14);
            SyzygyTables tables = SyzygyTables.open(folder.toString());
            assertEquals(-value, wdl(tables, forced));
            assertEquals(-value * 101, dtz(tables, forced));
        }
    }

    @Test
    void aWinThatNoMoveKeepsIsADamagedTable() throws IOException {
        Path folder = scratch();
        Files.copy(fixtures().resolve("KBvK.rtbz"), folder.resolve("KBvK.rtbz"));
        byte[] damaged = Files.readAllBytes(fixtures().resolve("KBvK.rtbw"));
        damaged[13] = 3;
        Files.write(folder.resolve("KBvK.rtbw"), damaged);
        SyzygyTables tables = SyzygyTables.open(folder.toString());
        String position = "8/8/8/4k3/8/8/8/2B1K3 b - - 0 1";
        assertEquals(1, wdl(tables, position));
        assertEquals(FAILED, dtz(tables, position));
    }

    @Test
    void aForcedEnPassantCaptureReplacesTheStalemate() throws IOException {
        Path folder = scratch();
        // KRPvKP: a draw everywhere. KRvKP, reached by the capture: a win for the side to move everywhere.
        writeConstantTable(folder.resolve("KRPvKP.rtbw"), 0, 1, 9, 6, 4, 14);
        writeConstantTable(folder.resolve("KRvKP.rtbw"), 2, 9, 6, 4, 14);
        SyzygyTables tables = SyzygyTables.open(folder.toString());
        String forced = "8/8/8/8/6Pp/5K1k/4R3/8 b - g3 0 1";
        assertEquals(-2, wdl(tables, forced));
        assertEquals(-1, dtz(tables, forced));
        assertEquals(0, wdl(tables, forced.replace(" g3 ", " - ")));
        assertEquals(0, dtz(tables, forced.replace(" g3 ", " - ")));
    }

    /** Writes a WDL table of unlike sides with pawns that holds {@code wdl} for every position. */
    static void writeConstantTable(Path file, int wdl, int... pieces) throws IOException {
        boolean bothPawns = (pieces[1] & 7) == 1;
        ByteBuffer out = ByteBuffer.allocate(64 + 16).order(ByteOrder.LITTLE_ENDIAN);
        out.putInt(0x5d23e871).put((byte) 3);
        for (int pawnFile = 0; pawnFile < 4; pawnFile++) {
            out.put((byte) 0);
            if (bothPawns) out.put((byte) 0x11);
            for (int piece : pieces) out.put((byte) (piece | piece << 4));
        }
        if (out.position() % 2 != 0) out.put((byte) 0);
        for (int subTable = 0; subTable < 8; subTable++) out.put((byte) 0x80).put((byte) (wdl + 2));
        Files.write(file, out.array());
    }

    /**
     * Writes a KRvKP table whose first {@code coded} sub-tables (a- or h-pawn: White to move, then Black) are Huffman
     * coded, with codes of one bit that both mean a win. The other sub-tables hold a draw.
     *
     * @param symbols 2 for the two leaves the codes name; more add a chain that no code uses, in which each symbol stands
     *                for the next one and a leaf
     */
    private static void writeCodedTable(Path file, int coded, int blockBits, int blocks, int symbols) throws IOException {
        ByteBuffer out = ByteBuffer.allocate(625 * 64 + 16).order(ByteOrder.LITTLE_ENDIAN); // the size of a table file
        out.putInt(0x5d23e871).put((byte) 3);
        for (int pawnFile = 0; pawnFile < 4; pawnFile++) {
            out.put((byte) 0);
            for (int piece : new int[] {9, 6, 4, 14}) out.put((byte) (piece | piece << 4));
        }
        out.position(26);
        for (int sub = 0; sub < coded; sub++) {
            // Flags, block bits, index bits, extra blocks, blocks, longest and shortest code, first symbol, symbols.
            out.put((byte) 0).put((byte) blockBits).put((byte) 16).put((byte) 0).putInt(blocks);
            out.put((byte) 1).put((byte) 1).putShort((short) 0).putShort((short) symbols);
            for (int symbol = 0; symbol < symbols; symbol++) {
                if (symbol < 2 || symbol == symbols - 1) {
                    out.put((byte) 4).put((byte) 0xF0).put((byte) 0xFF); // a leaf with the value 4
                } else {
                    out.put((byte) (symbol + 1)).put((byte) (symbol + 1 >> 8)).put((byte) 0);
                }
            }
        }
        for (int sub = coded; sub < 8; sub++) out.put((byte) 0x80).put((byte) 2);
        // The index tables: 22 entries of block 0, offset 32768. Then a block of 65536 values, all bits 0.
        for (int entry = 0; entry < 22 * coded; entry++) out.putInt(0).putShort((short) 0x8000);
        out.putShort((short) 0xFFFF);
        Files.write(file, out.array());
    }

    private static int codedWin(int coded, int blockBits, int blocks, int symbols) throws IOException {
        Path folder = scratch();
        writeCodedTable(folder.resolve("KRvKP.rtbw"), coded, blockBits, blocks, symbols);
        return wdl(SyzygyTables.open(folder.toString()), "7k/8/8/7p/8/8/8/R3K3 w - - 0 1");
    }

    /** Two times 2^31 blocks of 2^31 bytes end past the largest long, where the check of the length saw a small end. */
    @Test
    void aBlockCountThatOverflowsThePositionIsRefused() throws IOException {
        assertEquals(2, codedWin(2, 14, 1, 2), "the same table with one block");
        assertEquals(FAILED, codedWin(2, 31, Integer.MIN_VALUE, 2));
    }

    /** A symbol stands for at most 256 values, so no chain of a sound table is deeper. */
    @Test
    void aChainOfSymbolsDeeperThanAnySoundOneIsRefused() throws IOException {
        assertEquals(2, codedWin(1, 14, 1, 258), "a chain of 256 values");
        assertEquals(FAILED, codedWin(1, 14, 1, 259));
        assertEquals(FAILED, codedWin(1, 14, 1, 4096));
    }

    @Test
    void threadsShareTablesThatNoneHasOpenedYet() throws Exception {
        List<Row> rows = rows(fixtures().resolve("expected.txt"));
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            for (int run = 0; run < 20; run++) {
                SyzygyTables tables = SyzygyTables.open(fixtures().toString());
                List<Future<?>> threads = new ArrayList<>();
                for (int thread = 0; thread < 4; thread++) {
                    int first = thread * rows.size() / 4;
                    threads.add(pool.submit(() -> {
                        SyzygyProbe probe = new SyzygyProbe(tables);
                        for (int i = 0; i < rows.size(); i++) {
                            Row row = rows.get((first + i) % rows.size());
                            Board board = searchBoard(row.fen());
                            assertEquals(row.wdl(), probe.wdl(board), row.fen());
                            assertEquals(row.dtz(), probe.dtz(board), row.fen());
                        }
                    }));
                }
                for (Future<?> thread : threads) thread.get();
            }
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    void probingAllocatesNothingOnceTheTablesAreMapped() throws IOException {
        SyzygyProbe probe = new SyzygyProbe(SyzygyTables.open(fixtures().toString()));
        // Positions that need a missing table fail without allocating too, so they stay in.
        List<Board> boards = new ArrayList<>();
        for (Row row : rows(fixtures().resolve("expected.txt"))) boards.add(searchBoard(row.fen()));
        com.sun.management.ThreadMXBean mx = (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
        long id = Thread.currentThread().getId();
        long sink = 0;
        for (int i = 0; i < 3; i++) {
            for (Board board : boards) sink += probe.wdl(board) + probe.dtz(board);   // maps the tables
        }
        mx.getThreadAllocatedBytes(id);                              // first call allocates its own bookkeeping
        long measured = mx.getThreadAllocatedBytes(id);
        long overhead = mx.getThreadAllocatedBytes(id) - measured;   // cost of one measurement call
        long before = mx.getThreadAllocatedBytes(id);
        for (int i = 0, n = boards.size(); i < n; i++) sink += probe.wdl(boards.get(i)) + probe.dtz(boards.get(i));
        long after = mx.getThreadAllocatedBytes(id);
        if (sink == 42) System.out.print("");                       // keep the loop observable
        assertEquals(0L, after - before - overhead, "probing " + boards.size() + " positions allocated");
    }
}
