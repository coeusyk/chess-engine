package coeusyk.game.chess.core.models;

import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.search.Searcher;
import org.junit.jupiter.api.Test;

import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The square-indexed piece array must equal the reference scan of the 12 bitboards
 * ({@code Board.getPieceFromBitboards}) on all 64 squares after FEN loading, every make, every unmake and every null
 * move, and make followed by unmake must restore it exactly. {@code getPiece} reads the array, so a stale square is a
 * wrong move in the search.
 */
class SquareLookupDifferentialTest {

    private static final String[] STARTS = {
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            // Castling, short and long, both colors, with a black reply available.
            "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
            "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1",
            // En passant pending for white and for black, with and without a legal capture.
            "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
            "rnbqkbnr/pppp1ppp/8/8/3Pp3/5N2/PPP1PPPP/RNBQKB1R b KQkq d3 0 3",
            "8/4k3/8/3pP3/8/8/8/4K3 w - d6 0 1",
            "4k3/8/8/8/K2Pp2r/8/8/8 b - d3 0 1",
            // Promotions with and without captures, both colors.
            "1n2k3/P1P5/8/8/8/8/p1p5/1N2K3 w - - 0 1",
            "1n2k3/P1P5/8/8/8/8/p1p5/1N2K3 b - - 0 1",
            "r1bqkb1r/pP1ppppp/8/8/8/8/PpPPPPPP/R1BQKB1R w KQkq - 0 1",
            // A bare endgame where null moves are the only tempo.
            "8/8/8/4k3/8/8/4P3/4K3 w - - 0 1",
    };

    private int captures, enPassants, nullMoves;
    private final int[] promotions = new int[4];
    private final int[] castles = new int[4];   // white short, white long, black short, black long

    /** A board that checks the array against the bitboards after every state change, including inside a search. */
    private static final class CheckedBoard extends Board {
        int makes, unmakes, nulls, nullUnmakes;

        CheckedBoard(String fen) {
            super(fen);
            check(this, "after construction");
        }

        @Override
        public void makeMove(int packed) {
            super.makeMove(packed);
            makes++;
            check(this, "after make " + Move.from(packed) + "-" + Move.to(packed) + " flag " + Move.flag(packed));
        }

        @Override
        public void unmakeMove() {
            super.unmakeMove();
            unmakes++;
            check(this, "after unmake");
        }

        @Override
        public NullMoveState makeNullMove() {
            NullMoveState state = super.makeNullMove();
            nulls++;
            check(this, "after null move");
            return state;
        }

        @Override
        public void unmakeNullMove(NullMoveState state) {
            super.unmakeNullMove(state);
            nullUnmakes++;
            check(this, "after null unmake");
        }
    }

    private static void check(Board board, String when) {
        if (board.pieceArrayMatchesBitboards()) return;
        for (int square = 0; square < 64; square++) {
            assertEquals(board.getPieceFromBitboards(square), board.getPiece(square),
                    "square " + square + " " + when);
        }
    }

    @Test
    void arrayEqualsTheBitboardScanAfterFenLoading() {
        for (String start : STARTS) {
            Board board = new Board(start);
            check(board, "FEN " + start);
            int[] grid = board.getGrid();
            for (int square = 0; square < 64; square++) {
                assertEquals(board.getPieceFromBitboards(square), grid[square], start + " square " + square);
            }
            // getGrid returns a copy: writing to it must not change the board.
            Arrays.fill(grid, Piece.None);
            check(board, "after the grid copy was overwritten");
            assertEquals(board.getPieceFromBitboards(0), board.getPiece(0));
        }
    }

    @Test
    void getPieceKeepsItsBoundsCheck() {
        Board board = new Board();
        for (int bad : new int[] {-1, 64, Integer.MIN_VALUE, Integer.MAX_VALUE}) {
            boolean threw = false;
            try {
                board.getPiece(bad);
            } catch (IllegalArgumentException expected) {
                threw = true;
            }
            assertTrue(threw, "getPiece(" + bad + ") must throw IllegalArgumentException");
        }
    }

    @Test
    void arrayStaysEqualAndRoundTripsOverRandomGames() {
        Random random = new Random(400L);
        int[] moves = new int[256];
        for (String start : STARTS) {
            for (int game = 0; game < 60; game++) {
                CheckedBoard board = new CheckedBoard(start);
                // The Move form of make is driven in some games, the packed form in the others.
                boolean objectForm = (game & 1) == 1;
                Deque<int[]> grids = new ArrayDeque<>();
                for (int ply = 0; ply < 50; ply++) {
                    int count = MovesGenerator.generate(board, moves);
                    if (count == 0) break;
                    int[] before = board.getGrid();

                    // Every legal move round-trips: make then unmake gives back the exact array.
                    for (int i = 0; i < count; i++) {
                        board.makeMove(moves[i]);
                        board.unmakeMove();
                        assertArrayEquals(before, board.getGrid(), () -> "round trip changed the array in " + board.toFen());
                    }

                    // A null move leaves every square alone.
                    if (random.nextInt(4) == 0) {
                        Board.NullMoveState state = board.makeNullMove();
                        assertArrayEquals(before, board.getGrid(), "null move changed the array");
                        board.unmakeNullMove(state);
                        assertArrayEquals(before, board.getGrid(), "null unmake changed the array");
                        nullMoves++;
                    }

                    int move = moves[random.nextInt(count)];
                    int mover = board.getPiece(Move.from(move));
                    int victim = board.getPiece(Move.to(move));
                    count(move, mover, victim);
                    grids.push(before);
                    if (objectForm) {
                        board.makeMove(new Move(Move.from(move), Move.to(move), Move.reactionOf(move)));
                    } else {
                        board.makeMove(move);
                    }
                }
                // Unmaking the whole line restores the array of every earlier ply.
                while (!grids.isEmpty()) {
                    board.unmakeMove();
                    assertArrayEquals(grids.pop(), board.getGrid(), "unmaking the line did not restore the array");
                }
                assertArrayEquals(new Board(start).getGrid(), board.getGrid());
            }
        }
        assertTrue(captures > 500, "captures " + captures);
        assertTrue(enPassants > 5, "en passant captures " + enPassants);
        assertTrue(nullMoves > 100, "null moves " + nullMoves);
        for (int i = 0; i < 4; i++) {
            assertTrue(promotions[i] > 0, "promotion flag index " + i + " never played: " + Arrays.toString(promotions));
            assertTrue(castles[i] > 0, "castling index " + i + " never played: " + Arrays.toString(castles));
        }
    }

    @Test
    void everyPromotionAndCastlingFlagIsCheckedOnBothSidesOfMakeAndUnmake() {
        // Played explicitly so the coverage does not depend on the random walk reaching them.
        int[] moves = new int[256];
        String[] starts = {
                "1n2k3/P1P5/8/8/8/8/p1p5/1N2K3 w - - 0 1",
                "1n2k3/P1P5/8/8/8/8/p1p5/1N2K3 b - - 0 1",
                "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
                "r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1",
                "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3",
                "rnbqkbnr/pppp1ppp/8/8/3Pp3/5N2/PPP1PPPP/RNBQKB1R b KQkq d3 0 3",
        };
        int special = 0;
        for (String start : starts) {
            CheckedBoard board = new CheckedBoard(start);
            int count = MovesGenerator.generate(board, moves);
            for (int i = 0; i < count; i++) {
                int flag = Move.flag(moves[i]);
                if (flag == Move.FLAG_NORMAL || flag == Move.FLAG_EP_TARGET) continue;
                int[] before = board.getGrid();
                board.makeMove(moves[i]);
                board.unmakeMove();
                assertArrayEquals(before, board.getGrid(), start + " flag " + flag);
                special++;
            }
        }
        assertTrue(special >= 30, "special moves exercised: " + special);
    }

    @Test
    void searchKeepsTheArrayEqualAtEveryMakeAndUnmakeIncludingNullMoves() {
        String[] positions = {
                STARTS[0], STARTS[1], STARTS[3], STARTS[4], STARTS[7], STARTS[11], STARTS[14],
                "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R1BQ1RK1 w - - 0 9",
        };
        long makes = 0, nulls = 0;
        for (String fen : positions) {
            CheckedBoard board = new CheckedBoard(fen);
            int[] before = board.getGrid();
            new Searcher().searchDepth(board, 7);
            assertArrayEquals(before, board.getGrid(), "search left the array changed in " + fen);
            check(board, "after search");
            makes += board.makes;
            nulls += board.nulls;
            assertEquals(board.nulls, board.nullUnmakes, fen);
        }
        assertTrue(makes > 10_000,"search made " + makes + " moves on the checked boards");
        assertTrue(nulls > 100, "search made " + nulls + " null moves on the checked boards");
    }

    @Test
    void snapshotAndFenCopiesAgreeWithTheOriginalAfterPlay() {
        Random random = new Random(7L);
        int[] moves = new int[256];
        for (String start : STARTS) {
            Board board = new Board(start);
            for (int ply = 0; ply < 40; ply++) {
                int count = MovesGenerator.generate(board, moves);
                if (count == 0) break;
                board.makeMove(moves[random.nextInt(count)]);
            }
            assertArrayEquals(board.getGrid(), new Board(board.toFen()).getGrid(), start);
            Board copy = board.snapshotForSearch().newBoard();
            assertArrayEquals(board.getGrid(), copy.getGrid(), start);
            check(copy, "snapshot copy");
        }
    }

    private void count(int move, int mover, int victim) {
        int flag = Move.flag(move);
        if (victim != Piece.None) captures++;
        boolean white = Piece.isWhite(mover);
        switch (flag) {
            case Move.FLAG_EN_PASSANT -> { enPassants++; captures++; }
            case Move.FLAG_CASTLING_K -> castles[white ? 0 : 2]++;
            case Move.FLAG_CASTLING_Q -> castles[white ? 1 : 3]++;
            case Move.FLAG_PROMO_Q -> promotions[0]++;
            case Move.FLAG_PROMO_R -> promotions[1]++;
            case Move.FLAG_PROMO_B -> promotions[2]++;
            case Move.FLAG_PROMO_N -> promotions[3]++;
            default -> { }
        }
    }
}
