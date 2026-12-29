/*
 * Translated from src/tbprobe.c of Fathom (https://github.com/jdart1/Fathom, commit c9c6fef0).
 *
 * Copyright (c) 2013-2018 Ronald de Man
 * Copyright (c) 2015 basil00
 * Modifications Copyright (c) 2016-2024 by Jon Dart
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
 * documentation files (the "Software"), to deal in the Software without restriction, including without limitation
 * the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
 * to permit persons to whom the Software is furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all copies or substantial portions of
 * the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
 * THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
 * CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
 * DEALINGS IN THE SOFTWARE.
 */
package coeusyk.game.chess.core.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The standard chess Syzygy WDL ({@code .rtbw}) and DTZ ({@code .rtbz}) files of a set of folders, and the decoder of
 * one position's entry in them. One instance is shared by all threads; each thread probes through its own
 * {@link SyzygyProbe}.
 *
 * <p>A file is mapped and its header read on the first probe that needs it, and the mapping lasts until this object is
 * garbage collected. A file that is empty, truncated, foreign or 2 GiB or larger (one mapping cannot hold it) makes its
 * table unavailable, so the probes that need it fail. DTM tables, other chess variants and more than seven pieces are
 * not supported.
 */
public final class SyzygyTables {

    static final int MAX_PIECES = 7;
    /** {@link #lookup} on a DTZ table that holds only the positions with the other side to move. */
    static final int OTHER_SIDE = SyzygyProbe.FAILED + 1;

    private static final int WDL_MAGIC = 0x5d23e871;
    private static final int DTZ_MAGIC = 0xa50c66d7;
    private static final long MAX_FILE_SIZE = Integer.MAX_VALUE - 63;
    private static final int MAX_SYMBOLS = 4096;
    private static final Pattern FILE_NAME = Pattern.compile("(K[QRBNP]*)v(K[QRBNP]*)\\.(rtbw|rtbz)");
    /** A marker for a table that is missing or could not be read. */
    private static final Table UNAVAILABLE = new Table(null);

    private static final int[] OFF_DIAG = {
          0,  -1,  -1,  -1,  -1,  -1,  -1,  -1,
          1,   0,  -1,  -1,  -1,  -1,  -1,  -1,
          1,   1,   0,  -1,  -1,  -1,  -1,  -1,
          1,   1,   1,   0,  -1,  -1,  -1,  -1,
          1,   1,   1,   1,   0,  -1,  -1,  -1,
          1,   1,   1,   1,   1,   0,  -1,  -1,
          1,   1,   1,   1,   1,   1,   0,  -1,
          1,   1,   1,   1,   1,   1,   1,   0
    };
    private static final int[] TRIANGLE = {
          6,   0,   1,   2,   2,   1,   0,   6,
          0,   7,   3,   4,   4,   3,   7,   0,
          1,   3,   8,   5,   5,   8,   3,   1,
          2,   4,   5,   9,   9,   5,   4,   2,
          2,   4,   5,   9,   9,   5,   4,   2,
          1,   3,   8,   5,   5,   8,   3,   1,
          0,   7,   3,   4,   4,   3,   7,   0,
          6,   0,   1,   2,   2,   1,   0,   6
    };
    private static final int[] FLIP_DIAG = {
          0,   8,  16,  24,  32,  40,  48,  56,
          1,   9,  17,  25,  33,  41,  49,  57,
          2,  10,  18,  26,  34,  42,  50,  58,
          3,  11,  19,  27,  35,  43,  51,  59,
          4,  12,  20,  28,  36,  44,  52,  60,
          5,  13,  21,  29,  37,  45,  53,  61,
          6,  14,  22,  30,  38,  46,  54,  62,
          7,  15,  23,  31,  39,  47,  55,  63
    };
    private static final int[] LOWER = {
         28,   0,   1,   2,   3,   4,   5,   6,
          0,  29,   7,   8,   9,  10,  11,  12,
          1,   7,  30,  13,  14,  15,  16,  17,
          2,   8,  13,  31,  18,  19,  20,  21,
          3,   9,  14,  18,  32,  22,  23,  24,
          4,  10,  15,  19,  22,  33,  25,  26,
          5,  11,  16,  20,  23,  25,  34,  27,
          6,  12,  17,  21,  24,  26,  27,  35
    };
    private static final int[] DIAG = {
          0,   0,   0,   0,   0,   0,   0,   8,
          0,   1,   0,   0,   0,   0,   9,   0,
          0,   0,   2,   0,   0,  10,   0,   0,
          0,   0,   0,   3,  11,   0,   0,   0,
          0,   0,   0,  12,   4,   0,   0,   0,
          0,   0,  13,   0,   0,   5,   0,   0,
          0,  14,   0,   0,   0,   0,   6,   0,
         15,   0,   0,   0,   0,   0,   0,   7
    };
    private static final int[] FLAP = {
          0,   0,   0,   0,   0,   0,   0,   0,
          0,   6,  12,  18,  18,  12,   6,   0,
          1,   7,  13,  19,  19,  13,   7,   1,
          2,   8,  14,  20,  20,  14,   8,   2,
          3,   9,  15,  21,  21,  15,   9,   3,
          4,  10,  16,  22,  22,  16,  10,   4,
          5,  11,  17,  23,  23,  17,  11,   5,
          0,   0,   0,   0,   0,   0,   0,   0
    };
    private static final int[] PAWN_TWIST = {
          0,   0,   0,   0,   0,   0,   0,   0,
         47,  35,  23,  11,  10,  22,  34,  46,
         45,  33,  21,   9,   8,  20,  32,  44,
         43,  31,  19,   7,   6,  18,  30,  42,
         41,  29,  17,   5,   4,  16,  28,  40,
         39,  27,  15,   3,   2,  14,  26,  38,
         37,  25,  13,   1,   0,  12,  24,  36,
          0,   0,   0,   0,   0,   0,   0,   0
    };
    private static final int[][] KK_INDEX = {
        {
             -1,  -1,  -1,   0,   1,   2,   3,   4,
             -1,  -1,  -1,   5,   6,   7,   8,   9,
             10,  11,  12,  13,  14,  15,  16,  17,
             18,  19,  20,  21,  22,  23,  24,  25,
             26,  27,  28,  29,  30,  31,  32,  33,
             34,  35,  36,  37,  38,  39,  40,  41,
             42,  43,  44,  45,  46,  47,  48,  49,
             50,  51,  52,  53,  54,  55,  56,  57
        },
        {
             58,  -1,  -1,  -1,  59,  60,  61,  62,
             63,  -1,  -1,  -1,  64,  65,  66,  67,
             68,  69,  70,  71,  72,  73,  74,  75,
             76,  77,  78,  79,  80,  81,  82,  83,
             84,  85,  86,  87,  88,  89,  90,  91,
             92,  93,  94,  95,  96,  97,  98,  99,
            100, 101, 102, 103, 104, 105, 106, 107,
            108, 109, 110, 111, 112, 113, 114, 115
        },
        {
            116, 117,  -1,  -1,  -1, 118, 119, 120,
            121, 122,  -1,  -1,  -1, 123, 124, 125,
            126, 127, 128, 129, 130, 131, 132, 133,
            134, 135, 136, 137, 138, 139, 140, 141,
            142, 143, 144, 145, 146, 147, 148, 149,
            150, 151, 152, 153, 154, 155, 156, 157,
            158, 159, 160, 161, 162, 163, 164, 165,
            166, 167, 168, 169, 170, 171, 172, 173
        },
        {
            174,  -1,  -1,  -1, 175, 176, 177, 178,
            179,  -1,  -1,  -1, 180, 181, 182, 183,
            184,  -1,  -1,  -1, 185, 186, 187, 188,
            189, 190, 191, 192, 193, 194, 195, 196,
            197, 198, 199, 200, 201, 202, 203, 204,
            205, 206, 207, 208, 209, 210, 211, 212,
            213, 214, 215, 216, 217, 218, 219, 220,
            221, 222, 223, 224, 225, 226, 227, 228
        },
        {
            229, 230,  -1,  -1,  -1, 231, 232, 233,
            234, 235,  -1,  -1,  -1, 236, 237, 238,
            239, 240,  -1,  -1,  -1, 241, 242, 243,
            244, 245, 246, 247, 248, 249, 250, 251,
            252, 253, 254, 255, 256, 257, 258, 259,
            260, 261, 262, 263, 264, 265, 266, 267,
            268, 269, 270, 271, 272, 273, 274, 275,
            276, 277, 278, 279, 280, 281, 282, 283
        },
        {
            284, 285, 286, 287, 288, 289, 290, 291,
            292, 293,  -1,  -1,  -1, 294, 295, 296,
            297, 298,  -1,  -1,  -1, 299, 300, 301,
            302, 303,  -1,  -1,  -1, 304, 305, 306,
            307, 308, 309, 310, 311, 312, 313, 314,
            315, 316, 317, 318, 319, 320, 321, 322,
            323, 324, 325, 326, 327, 328, 329, 330,
            331, 332, 333, 334, 335, 336, 337, 338
        },
        {
             -1,  -1, 339, 340, 341, 342, 343, 344,
             -1,  -1, 345, 346, 347, 348, 349, 350,
             -1,  -1, 441, 351, 352, 353, 354, 355,
             -1,  -1,  -1, 442, 356, 357, 358, 359,
             -1,  -1,  -1,  -1, 443, 360, 361, 362,
             -1,  -1,  -1,  -1,  -1, 444, 363, 364,
             -1,  -1,  -1,  -1,  -1,  -1, 445, 365,
             -1,  -1,  -1,  -1,  -1,  -1,  -1, 446
        },
        {
             -1,  -1,  -1, 366, 367, 368, 369, 370,
             -1,  -1,  -1, 371, 372, 373, 374, 375,
             -1,  -1,  -1, 376, 377, 378, 379, 380,
             -1,  -1,  -1, 447, 381, 382, 383, 384,
             -1,  -1,  -1,  -1, 448, 385, 386, 387,
             -1,  -1,  -1,  -1,  -1, 449, 388, 389,
             -1,  -1,  -1,  -1,  -1,  -1, 450, 390,
             -1,  -1,  -1,  -1,  -1,  -1,  -1, 451
        },
        {
            452, 391, 392, 393, 394, 395, 396, 397,
             -1,  -1,  -1,  -1, 398, 399, 400, 401,
             -1,  -1,  -1,  -1, 402, 403, 404, 405,
             -1,  -1,  -1,  -1, 406, 407, 408, 409,
             -1,  -1,  -1,  -1, 453, 410, 411, 412,
             -1,  -1,  -1,  -1,  -1, 454, 413, 414,
             -1,  -1,  -1,  -1,  -1,  -1, 455, 415,
             -1,  -1,  -1,  -1,  -1,  -1,  -1, 456
        },
        {
            457, 416, 417, 418, 419, 420, 421, 422,
             -1, 458, 423, 424, 425, 426, 427, 428,
             -1,  -1,  -1,  -1,  -1, 429, 430, 431,
             -1,  -1,  -1,  -1,  -1, 432, 433, 434,
             -1,  -1,  -1,  -1,  -1, 435, 436, 437,
             -1,  -1,  -1,  -1,  -1, 459, 438, 439,
             -1,  -1,  -1,  -1,  -1,  -1, 460, 440,
             -1,  -1,  -1,  -1,  -1,  -1,  -1, 461
        }
    };

    private static final int[] FILE_TO_FILE = { 0, 1, 2, 3, 3, 2, 1, 0 };
    private static final int[] WDL_TO_MAP = { 1, 3, 0, 2, 0 };
    private static final int[] PA_FLAGS = { 8, 0, 0, 0, 4 };

    private static final long[][] BINOMIAL = new long[7][64];
    private static final long[][] PAWN_INDEX = new long[6][24];
    private static final long[][] PAWN_FACTOR = new long[6][4];

    static {
        for (int k = 0; k < 7; k++) {
            for (int n = 0; n < 64; n++) {
                long f = 1;
                long l = 1;
                for (int i = 0; i < k; i++) {
                    f *= n - i;
                    l *= i + 1;
                }
                BINOMIAL[k][n] = f / l;
            }
        }
        for (int i = 0; i < 6; i++) {
            long sum = 0;
            for (int j = 0; j < 24; j++) {
                PAWN_INDEX[i][j] = sum;
                sum += BINOMIAL[i][PAWN_TWIST[(1 + j % 6) * 8 + j / 6]];
                if ((j + 1) % 6 == 0) {
                    PAWN_FACTOR[i][j / 6] = sum;
                    sum = 0;
                }
            }
        }
    }

    private final long[] keys;
    private final Material[] materials;
    private final int maxPieces;
    private final int wdlFiles;
    private final int dtzFiles;

    private SyzygyTables(Map<Long, Material> byKey) {
        keys = new long[byKey.size()];
        materials = new Material[byKey.size()];
        int i = 0;
        int largest = 0;
        int wdl = 0;
        int dtz = 0;
        for (Map.Entry<Long, Material> entry : byKey.entrySet()) {
            Material material = entry.getValue();
            keys[i] = entry.getKey();
            materials[i++] = material;
            if (material.key != entry.getKey()) continue; // the mirrored key of a material already counted
            if (material.wdlFile != null) {
                largest = Math.max(largest, material.pieces);
                wdl++;
            }
            if (material.dtzFile != null) dtz++;
        }
        maxPieces = largest;
        wdlFiles = wdl;
        dtzFiles = dtz;
    }

    /**
     * Scans the folders for table files by their names, such as {@code KRPvKR.rtbw}. Nothing is read yet.
     *
     * @param path folders separated by {@link File#pathSeparator}; one that does not exist is skipped, and of two files
     *             with the same name the one in the earlier folder is used
     */
    public static SyzygyTables open(String path) {
        Map<Long, Material> byKey = new TreeMap<>();
        for (String folder : path.split(File.pathSeparator)) {
            File[] files = new File(folder).listFiles();
            if (files == null) continue;
            for (File file : files) {
                Matcher name = FILE_NAME.matcher(file.getName());
                long size = file.length();
                // A complete table is a multiple of 64 bytes followed by a checksum of 16.
                if (!name.matches() || !file.isFile() || (size & 63) != 16 || size > MAX_FILE_SIZE) continue;
                int pieces = name.group(1).length() + name.group(2).length();
                if (pieces < 3 || pieces > MAX_PIECES) continue;
                add(byKey, new Material(name.group(1), name.group(2)), file, name.group(3).equals("rtbz"));
            }
        }
        return new SyzygyTables(byKey);
    }

    private static void add(Map<Long, Material> byKey, Material named, File file, boolean dtz) {
        Material material = byKey.get(named.key);
        if (material == null) {
            material = named;
            byKey.put(named.key, named);
            byKey.put(mirror(named.key), named);
        } else if (material.key != named.key) {
            return; // the same pieces with the colors the other way round: its contents would not match
        }
        if (dtz && material.dtzFile == null) {
            material.dtzFile = file;
        } else if (!dtz && material.wdlFile == null) {
            material.wdlFile = file;
        }
    }

    /** The largest number of pieces, kings included, for which a WDL file exists; 0 without any. */
    public int maxPieces() {
        return maxPieces;
    }

    public int wdlFiles() {
        return wdlFiles;
    }

    public int dtzFiles() {
        return dtzFiles;
    }

    // ==================== Material keys ====================

    /** Piece counts, four bits each: White pawns to queens in the low 20 bits, Black's in the next 20. */
    private static long materialKey(Board board) {
        long white = halfKey(board.getWhitePawns(), board.getWhiteKnights(), board.getWhiteBishops(),
                board.getWhiteRooks(), board.getWhiteQueens());
        long black = halfKey(board.getBlackPawns(), board.getBlackKnights(), board.getBlackBishops(),
                board.getBlackRooks(), board.getBlackQueens());
        return white | black << 20;
    }

    private static long halfKey(long pawns, long knights, long bishops, long rooks, long queens) {
        return Long.bitCount(pawns) | Long.bitCount(knights) << 4 | Long.bitCount(bishops) << 8
                | Long.bitCount(rooks) << 12 | (long) Long.bitCount(queens) << 16;
    }

    private static long mirror(long key) {
        return key >>> 20 | (key & 0xFFFFF) << 20;
    }

    // ==================== Probing ====================

    /**
     * The entry of the position in its table, with no capture search: for WDL the value from -2 to 2, for DTZ the
     * distance stored for a position of WDL value {@code wdl}.
     *
     * @param squares scratch of at least {@link #MAX_PIECES} entries, owned by the calling thread
     * @return the value, {@link SyzygyProbe#FAILED} when the table is missing or unreadable, or {@link #OTHER_SIDE}
     */
    int lookup(Board board, int[] squares, boolean dtz, int wdl) {
        long key = materialKey(board);
        if (!dtz && key == 0) return 0; // two bare kings
        int at = Arrays.binarySearch(keys, key);
        if (at < 0) return SyzygyProbe.FAILED;
        Material material = materials[at];
        Table table = table(material, dtz);
        if (table == UNAVAILABLE) return SyzygyProbe.FAILED;
        try {
            return decode(material, table, board, key != material.key, squares, dtz, wdl);
        } catch (RuntimeException | InternalError unreadable) {
            // The header was sound but the compressed data is not, or the mapped file was cut short or cannot be read any
            // more, which the virtual machine reports as an InternalError.
            return SyzygyProbe.FAILED;
        }
    }

    private Table table(Material material, boolean dtz) {
        Table table = dtz ? material.dtz : material.wdl;
        if (table == null) {
            synchronized (this) {
                table = dtz ? material.dtz : material.wdl;
                if (table == null) {
                    table = load(material, dtz);
                    if (dtz) {
                        material.dtz = table;
                    } else {
                        material.wdl = table;
                    }
                }
            }
        }
        return table;
    }

    private static int decode(Material material, Table table, Board board, boolean mirrored, int[] squares,
                              boolean dtz, int wdl) {
        // A table is stored from the side of the first name; a symmetric one only with White to move.
        boolean blackToMove = board.getActiveColor() == Piece.Black;
        boolean flip = material.symmetric ? blackToMove : mirrored;
        int side = material.symmetric || blackToMove == flip ? 0 : 1;

        Sub sub = table.subs[0];
        int mirror = material.pawns && flip ? 56 : 0;
        int filled = 0;
        int file = 0;
        if (material.pawns) {
            filled = fillSquares(board, sub.pieces[0], flip, mirror, squares, 0);
            file = leadingPawn(squares, material.leadPawns);
            sub = table.subs[file];
        }
        if (dtz) {
            if ((sub.flags & 1) != side && !material.symmetric) return OTHER_SIDE;
        } else {
            sub = table.subs[file + (material.pawns ? 4 : 1) * side];
        }
        while (filled < material.pieces) {
            filled = fillSquares(board, sub.pieces[filled], flip, mirror, squares, filled);
        }

        int entry = decompress(table.data, sub, encode(squares, sub, material));
        if (!dtz) {
            int stored = entry & 0xFF; // 0 to 4 in a sound table
            return stored > 4 ? SyzygyProbe.FAILED : stored - 2;
        }

        int value = entry & 0x0FFF;
        int flags = sub.flags;
        if ((flags & 2) != 0) {
            int index = table.mapIndex[file][WDL_TO_MAP[wdl + 2]] + value;
            value = (flags & 16) == 0
                    ? table.data.get(table.map + index) & 0xFF
                    : table.data.getShort(table.map + 2 * index) & 0xFFFF;
        }
        if ((flags & PA_FLAGS[wdl + 2]) == 0 || (wdl & 1) != 0) value *= 2;
        return value;
    }

    /**
     * Appends the squares of one kind of piece, a1 = 0 and ascending, and returns the new count. {@code piece} is a
     * table's code: 1 to 6 for a White pawn to king, plus 8 for Black.
     */
    private static int fillSquares(Board board, int piece, boolean flip, int mirror, int[] squares, int count) {
        boolean white = (piece < 8) != flip;
        long bitboard = switch (piece & 7) {
            case Piece.Pawn -> white ? board.getWhitePawns() : board.getBlackPawns();
            case Piece.Knight -> white ? board.getWhiteKnights() : board.getBlackKnights();
            case Piece.Bishop -> white ? board.getWhiteBishops() : board.getBlackBishops();
            case Piece.Rook -> white ? board.getWhiteRooks() : board.getBlackRooks();
            case Piece.Queen -> white ? board.getWhiteQueens() : board.getBlackQueens();
            default -> white ? board.getWhiteKing() : board.getBlackKing();
        };
        // The board counts from a8, the tables from a1.
        bitboard = Long.reverseBytes(bitboard);
        do {
            squares[count++] = Long.numberOfTrailingZeros(bitboard) ^ mirror;
            bitboard &= bitboard - 1;
        } while (bitboard != 0);
        return count;
    }

    // ==================== Position index ====================

    private static void swap(int[] squares, int i, int j) {
        int square = squares[i];
        squares[i] = squares[j];
        squares[j] = square;
    }

    /** Puts the leading pawn first and returns which of the four files, a to d after mirroring, it stands on. */
    private static int leadingPawn(int[] p, int leadPawns) {
        for (int i = 1; i < leadPawns; i++) {
            if (FLAP[p[0]] > FLAP[p[i]]) swap(p, 0, i);
        }
        return FILE_TO_FILE[p[0] & 7];
    }

    /** The index of the placement in {@code p}, which it reorders and mirrors. */
    private static long encode(int[] p, Sub sub, Material material) {
        int n = material.pieces;
        long index;
        int k;

        if ((p[0] & 0x04) != 0) {
            for (int i = 0; i < n; i++) p[i] ^= 0x07;
        }

        if (!material.pawns) {
            if ((p[0] & 0x20) != 0) {
                for (int i = 0; i < n; i++) p[i] ^= 0x38;
            }
            for (int i = 0; i < n; i++) {
                if (OFF_DIAG[p[i]] != 0) {
                    if (OFF_DIAG[p[i]] > 0 && i < (material.kingPairOnly ? 2 : 3)) {
                        for (int j = 0; j < n; j++) p[j] = FLIP_DIAG[p[j]];
                    }
                    break;
                }
            }
            if (material.kingPairOnly) {
                index = KK_INDEX[TRIANGLE[p[0]]][p[1]];
                k = 2;
            } else {
                int s1 = p[1] > p[0] ? 1 : 0;
                int s2 = (p[2] > p[0] ? 1 : 0) + (p[2] > p[1] ? 1 : 0);
                if (OFF_DIAG[p[0]] != 0) {
                    index = TRIANGLE[p[0]] * 63 * 62 + (p[1] - s1) * 62 + (p[2] - s2);
                } else if (OFF_DIAG[p[1]] != 0) {
                    index = 6 * 63 * 62 + DIAG[p[0]] * 28 * 62 + LOWER[p[1]] * 62 + p[2] - s2;
                } else if (OFF_DIAG[p[2]] != 0) {
                    index = 6 * 63 * 62 + 4 * 28 * 62 + DIAG[p[0]] * 7 * 28 + (DIAG[p[1]] - s1) * 28 + LOWER[p[2]];
                } else {
                    index = 6 * 63 * 62 + 4 * 28 * 62 + 4 * 7 * 28 + DIAG[p[0]] * 7 * 6 + (DIAG[p[1]] - s1) * 6
                            + (DIAG[p[2]] - s2);
                }
                k = 3;
            }
            index *= sub.factor[0];
        } else {
            k = material.leadPawns;
            for (int i = 1; i < k; i++) {
                for (int j = i + 1; j < k; j++) {
                    if (PAWN_TWIST[p[i]] < PAWN_TWIST[p[j]]) swap(p, i, j);
                }
            }
            index = PAWN_INDEX[k - 1][FLAP[p[0]]];
            for (int i = 1; i < k; i++) index += BINOMIAL[k - i][PAWN_TWIST[p[i]]];
            index *= sub.factor[0];
            // The pawns of the other color can use the ranks 2 to 7 that the leading pawns leave.
            if (material.otherPawns > 0) {
                int end = k + material.otherPawns;
                index += groupIndex(p, k, end, 8) * sub.factor[k];
                k = end;
            }
        }

        while (k < n) {
            int end = k + sub.norm[k];
            index += groupIndex(p, k, end, 0) * sub.factor[k];
            k = end;
        }
        return index;
    }

    /** The rank of a group of like pieces among the squares not taken by the {@code from} pieces before it. */
    private static long groupIndex(int[] p, int from, int end, int firstSquare) {
        Arrays.sort(p, from, end);
        long rank = 0;
        for (int i = from; i < end; i++) {
            int skips = 0;
            for (int j = 0; j < from; j++) {
                if (p[i] > p[j]) skips++;
            }
            rank += BINOMIAL[i - from + 1][p[i] - skips - firstSquare];
        }
        return rank;
    }

    // ==================== Decompression ====================

    /** The entry at {@code index}: its two bytes, the first one low. */
    private static int decompress(ByteBuffer data, Sub sub, long index) {
        if (sub.idxBits == 0) return sub.constant;

        int mainIndex = Math.toIntExact(index >>> sub.idxBits);
        int entry = sub.indexTable + 6 * mainIndex;
        int block = data.getInt(entry);
        int literal = (int) (index & ((1L << sub.idxBits) - 1)) - (1 << (sub.idxBits - 1))
                + (data.getShort(entry + 4) & 0xFFFF);

        while (literal < 0) literal += (data.getShort(sub.sizeTable + 2 * --block) & 0xFFFF) + 1;
        while (literal > (data.getShort(sub.sizeTable + 2 * block) & 0xFFFF)) {
            literal -= (data.getShort(sub.sizeTable + 2 * block++) & 0xFFFF) + 1;
        }

        // Canonical Huffman codes, read from a big endian bit stream.
        int at = sub.blocks + (block << sub.blockBits);
        long code = Long.reverseBytes(data.getLong(at));
        at += 8;
        int emptyBits = 0;
        int symbol;
        for (;;) {
            int length = sub.minLen;
            while (Long.compareUnsigned(code, sub.base[length - sub.minLen]) < 0) length++;
            symbol = (data.getShort(sub.offsets + 2 * (length - sub.minLen)) & 0xFFFF)
                    + (int) ((code - sub.base[length - sub.minLen]) >>> (64 - length));
            int symbols = (sub.symLen[symbol] & 0xFF) + 1;
            if (literal < symbols) break;
            literal -= symbols;
            code <<= length;
            emptyBits += length;
            if (emptyBits >= 32) {
                emptyBits -= 32;
                code |= (Integer.reverseBytes(data.getInt(at)) & 0xFFFFFFFFL) << emptyBits;
                at += 4;
            }
        }

        // Expand the symbol down to the literal wanted.
        while (sub.symLen[symbol] != 0) {
            int pair = sub.symPat + 3 * symbol;
            int left = leftChild(data, pair);
            int symbols = (sub.symLen[left] & 0xFF) + 1;
            if (literal < symbols) {
                symbol = left;
            } else {
                literal -= symbols;
                symbol = rightChild(data, pair);
            }
        }
        return data.getShort(sub.symPat + 3 * symbol) & 0xFFFF;
    }

    private static int leftChild(ByteBuffer data, int pair) {
        return (data.get(pair + 1) & 0x0F) << 8 | data.get(pair) & 0xFF;
    }

    private static int rightChild(ByteBuffer data, int pair) {
        return (data.get(pair + 2) & 0xFF) << 4 | (data.get(pair + 1) & 0xFF) >> 4;
    }

    // ==================== Loading ====================

    private static Table load(Material material, boolean dtz) {
        File file = dtz ? material.dtzFile : material.wdlFile;
        if (file == null) return UNAVAILABLE;
        try (FileChannel channel = FileChannel.open(file.toPath(), StandardOpenOption.READ)) {
            ByteBuffer data = channel.map(FileChannel.MapMode.READ_ONLY, 0, channel.size());
            Table table = new Table(data.order(ByteOrder.LITTLE_ENDIAN));
            parse(material, table, dtz);
            return table;
        } catch (IOException | RuntimeException | InternalError unreadable) {
            return UNAVAILABLE;
        }
    }

    private static void require(boolean sound) {
        if (!sound) throw new IllegalStateException("not a sound Syzygy table");
    }

    /**
     * Reads the header of a mapped file and notes where each part of it lies. Positions are counted in a long, so a
     * header that claims more data than the file holds is caught at the end.
     */
    private static void parse(Material material, Table table, boolean dtz) {
        ByteBuffer data = table.data;
        require(data.getInt(0) == (dtz ? DTZ_MAGIC : WDL_MAGIC));
        // A WDL table of unlike sides holds both sides to move; a DTZ table only one.
        boolean split = !dtz && (data.get(4) & 1) != 0;
        require(dtz || split != material.symmetric);

        int files = material.pawns ? 4 : 1;
        int count = split ? 2 * files : files;
        long[] positions = new long[count];
        long at = 5;
        for (int file = 0; file < files; file++) {
            int header = (int) at;
            positions[file] = readPieces(material, table.subs[file] = new Sub(), data, header, 0, file);
            if (split) {
                Sub other = table.subs[files + file] = new Sub();
                positions[files + file] = readPieces(material, other, data, header, 4, file);
            }
            at += material.pieces + (material.otherPawns > 0 ? 2 : 1);
        }
        at += at & 1;

        long[][] sizes = new long[count][3];
        for (int file = 0; file < files; file++) {
            for (int i = file; i < count; i += files) {
                at = readPairs(table.subs[i], data, Math.toIntExact(at), positions[i], sizes[i], dtz);
            }
        }

        if (dtz) {
            table.map = Math.toIntExact(at);
            for (int file = 0; file < files; file++) {
                int flags = table.subs[file].flags;
                if ((flags & 2) == 0) continue;
                boolean wide = (flags & 16) != 0;
                if (wide) at += at & 1;
                for (int i = 0; i < 4; i++) {
                    table.mapIndex[file][i] = (int) (wide ? (at - table.map) / 2 + 1 : at - table.map + 1);
                    int here = Math.toIntExact(at);
                    at += wide ? 2 + 2 * (data.getShort(here) & 0xFFFF) : 1 + (data.get(here) & 0xFF);
                }
            }
            at += at & 1;
        }

        // The index tables of all sub-tables, then their block size tables, then their blocks. The order within each
        // pass is by file, then by side.
        for (int file = 0; file < files; file++) {
            for (int i = file; i < count; i += files) {
                table.subs[i].indexTable = (int) at;
                at += sizes[i][0];
            }
        }
        for (int file = 0; file < files; file++) {
            for (int i = file; i < count; i += files) {
                table.subs[i].sizeTable = (int) at;
                at += sizes[i][1];
            }
        }
        for (int file = 0; file < files; file++) {
            for (int i = file; i < count; i += files) {
                at = (at + 0x3F) & ~0x3FL;
                table.subs[i].blocks = (int) at;
                at += sizes[i][2];
            }
        }
        require(at <= data.limit());
    }

    /**
     * Reads the order of the pieces of one sub-table and works out the factor of each group of them.
     *
     * @return the number of placements, which is the number of positions in the sub-table
     */
    private static long readPieces(Material material, Sub sub, ByteBuffer data, int at, int shift, int file) {
        int n = material.pieces;
        boolean otherPawns = material.otherPawns > 0;
        int[] seen = new int[16];
        for (int i = 0; i < n; i++) {
            sub.pieces[i] = data.get(at + i + (otherPawns ? 2 : 1)) >> shift & 0x0F;
            seen[sub.pieces[i]]++;
        }
        // The pieces must be the ones the file name promises, or the decoder would look for others on the board.
        require(Arrays.equals(seen, material.counts));
        require(!material.pawns || (sub.pieces[0] & 7) == Piece.Pawn);

        int order = data.get(at) >> shift & 0x0F;
        int order2 = otherPawns ? data.get(at + 1) >> shift & 0x0F : 0x0F;

        int k = material.pawns ? material.leadPawns : material.kingPairOnly ? 2 : 3;
        sub.norm[0] = k;
        if (otherPawns) {
            sub.norm[k] = material.otherPawns;
            k += sub.norm[k];
        }
        for (int i = k; i < n; i += sub.norm[i]) {
            for (int j = i; j < n && sub.pieces[j] == sub.pieces[i]; j++) sub.norm[i]++;
        }

        int free = 64 - k;
        long f = 1;
        for (int i = 0; k < n || i == order || i == order2; i++) {
            if (i == order) {
                sub.factor[0] = f;
                f *= material.pawns ? PAWN_FACTOR[sub.norm[0] - 1][file] : material.kingPairOnly ? 462 : 31332;
            } else if (i == order2) {
                sub.factor[sub.norm[0]] = f;
                f *= placements(sub.norm[sub.norm[0]], 48 - sub.norm[0]);
            } else {
                sub.factor[k] = f;
                f *= placements(sub.norm[k], free);
                free -= sub.norm[k];
                k += sub.norm[k];
            }
        }
        return f;
    }

    /** The number of ways to put {@code k} like pieces on {@code n} squares. */
    private static long placements(int k, int n) {
        long f = n;
        long l = 1;
        for (int i = 1; i < k; i++) {
            f *= n - i;
            l *= i + 1;
        }
        return f / l;
    }

    /** Reads the Huffman and pair-substitution header of one sub-table and returns where the next one starts. */
    private static long readPairs(Sub sub, ByteBuffer data, int at, long positions, long[] sizes, boolean dtz) {
        sub.flags = data.get(at) & 0xFF;
        if ((sub.flags & 0x80) != 0) { // every position has the same value
            sub.constant = dtz ? 0 : data.get(at + 1) & 0xFF;
            return at + 2;
        }
        sub.blockBits = data.get(at + 1) & 0xFF;
        sub.idxBits = data.get(at + 2) & 0xFF;
        long realBlocks = data.getInt(at + 4) & 0xFFFFFFFFL;
        long blocks = realBlocks + (data.get(at + 3) & 0xFF);
        int maxLen = data.get(at + 8) & 0xFF;
        sub.minLen = data.get(at + 9) & 0xFF;
        int lengths = maxLen - sub.minLen + 1;
        require(sub.blockBits < 32 && sub.idxBits > 0 && sub.idxBits < 32
                && sub.minLen > 0 && lengths > 0 && maxLen <= 32);
        // No more blocks than the file can hold, so that the positions of the parts cannot overflow.
        require(realBlocks <= data.limit() >>> sub.blockBits);
        sub.offsets = at + 10;
        int symbols = data.getShort(at + 10 + 2 * lengths) & 0xFFFF;
        require(symbols <= MAX_SYMBOLS);
        sub.symPat = at + 12 + 2 * lengths;

        sizes[0] = 6 * ((positions + (1L << sub.idxBits) - 1) >>> sub.idxBits);
        sizes[1] = 2 * blocks;
        sizes[2] = realBlocks << sub.blockBits;

        sub.symLen = new byte[symbols];
        byte[] state = new byte[symbols];
        for (int symbol = 0; symbol < symbols; symbol++) {
            if (state[symbol] == 0) expandedLength(sub, data, symbol, state, 0);
        }

        sub.base = new long[lengths];
        for (int i = lengths - 2; i >= 0; i--) {
            sub.base[i] = (sub.base[i + 1] + (data.getShort(sub.offsets + 2 * i) & 0xFFFF)
                    - (data.getShort(sub.offsets + 2 * i + 2) & 0xFFFF)) >>> 1;
        }
        for (int i = 0; i < lengths; i++) sub.base[i] <<= 64 - (sub.minLen + i);

        return sub.symPat + 3L * symbols + (symbols & 1);
    }

    /** Fills {@code symLen}: the number of values a symbol stands for, minus one. */
    private static void expandedLength(Sub sub, ByteBuffer data, int symbol, byte[] state, int depth) {
        // A symbol stands for at most 256 values, so no chain of a sound table is deeper. A damaged one must not use up
        // the stack.
        require(depth < 256);
        state[symbol] = 1;
        int pair = sub.symPat + 3 * symbol;
        int right = rightChild(data, pair);
        if (right != 0x0FFF) {
            int left = leftChild(data, pair);
            if (state[left] == 0) expandedLength(sub, data, left, state, depth + 1);
            if (state[right] == 0) expandedLength(sub, data, right, state, depth + 1);
            require(state[left] == 2 && state[right] == 2); // a cycle would never end
            sub.symLen[symbol] = (byte) (sub.symLen[left] + sub.symLen[right] + 1);
        }
        state[symbol] = 2;
    }

    /** One material signature, spelled as its file names do: the first side of the name is White. */
    private static final class Material {
        final long key;
        final boolean symmetric;
        /** How many there are of each piece code (see {@link #fillSquares}). */
        final int[] counts = new int[16];
        final int pieces;
        final boolean pawns;
        /** Without pawns: the kings are the only pieces that are the only one of their kind. */
        final boolean kingPairOnly;
        /** The pawns of the color that leads the index, the one with fewer of them, and of the other color. */
        final int leadPawns;
        final int otherPawns;
        File wdlFile;
        File dtzFile;
        volatile Table wdl;
        volatile Table dtz;

        Material(String white, String black) {
            for (char piece : white.toCharArray()) counts[" PNBRQK".indexOf(piece)]++;
            for (char piece : black.toCharArray()) counts[" PNBRQK".indexOf(piece) + 8]++;
            key = countKey(0) | countKey(8) << 20;
            symmetric = key == mirror(key);
            pieces = white.length() + black.length();
            int whitePawns = counts[Piece.Pawn];
            int blackPawns = counts[Piece.Pawn + 8];
            pawns = whitePawns + blackPawns > 0;
            boolean blackLeads = blackPawns > 0 && (whitePawns == 0 || whitePawns > blackPawns);
            leadPawns = blackLeads ? blackPawns : whitePawns;
            otherPawns = blackLeads ? whitePawns : blackPawns;
            int singles = 0;
            for (int n : counts) {
                if (n == 1) singles++;
            }
            kingPairOnly = !pawns && singles == 2;
        }

        private long countKey(int color) {
            long half = 0;
            for (int type = Piece.Pawn; type <= Piece.Queen; type++) {
                half |= (long) counts[color + type] << 4 * (type - 1);
            }
            return half;
        }
    }

    /** One mapped file. */
    private static final class Table {
        final ByteBuffer data;
        /** By leading pawn file, plus 4 for the second side of a split table with pawns, or 1 without. */
        final Sub[] subs = new Sub[8];
        /** DTZ only: where the value maps start, and each map's offset in it, per file and WDL class. */
        final int[][] mapIndex = new int[4][4];
        int map;

        Table(ByteBuffer data) {
            this.data = data;
        }
    }

    /** One sub-table: how a placement becomes an index, and where the compressed values are. */
    private static final class Sub {
        final int[] pieces = new int[MAX_PIECES];
        final int[] norm = new int[MAX_PIECES];
        final long[] factor = new long[MAX_PIECES];
        int flags;
        int constant;
        int blockBits;
        int idxBits;
        int minLen;
        long[] base;
        byte[] symLen;
        int offsets;
        int symPat;
        int indexTable;
        int sizeTable;
        int blocks;
    }
}
