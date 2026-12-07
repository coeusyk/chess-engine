package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.bitboard.AttackTables;
import coeusyk.game.chess.core.bitboard.MagicBitboards;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;

/**
 * Replays the exchange of one capture on the board with make and unmake, with its own attacker search, and reports
 * which of the subtle rules of the evaluator the line exercised. Used by the differential test to count how many
 * compared calls reach each rule, and to cross-check the value of the line against the reference.
 *
 * <p>A line is the initial capture followed by the forced recaptures: each side takes with its least valuable legal
 * attacker, lowest square first, and an attacker that leaves its own king attacked is skipped.
 */
final class ExchangeClassifier {

    /** At some level an attacker was skipped as illegal and a later one of the same side then captured. */
    static final int SKIP_THEN_CAPTURE = 1;
    /** A skipped attacker was a blocker: taking it off the line would have revealed a further slider attacker. */
    static final int SKIPPED_BLOCKS_LINE = 2;
    /** A capture is illegal now that was legal before the opponent's last capture (a pin created by the line). */
    static final int PIN_CREATED = 4;
    /** A capture is legal now that was illegal before the opponent's last capture (a pin or check released). */
    static final int PIN_RELEASED = 8;
    /** The line holds at least three captures, the initial one included. */
    static final int DEPTH_THREE = 16;
    /** The last capture of a line of two or more is made by a king. */
    static final int KING_LAST = 32;
    /** A king capture was skipped because the square is defended. */
    static final int KING_SKIPPED = 64;
    /** A pawn recaptured onto the last rank, so it promoted during the exchange. */
    static final int PROMOTION_DURING = 128;
    /** The initial move is a capturing promotion. */
    static final int INITIAL_PROMOTION = 256;
    /** The initial move is en passant. */
    static final int INITIAL_EN_PASSANT = 512;

    static final String[] NAMES = {
        "skipThenCapture", "skippedBlocksLine", "pinCreated", "pinReleased", "depthThree", "kingLast", "kingSkipped",
        "promotionDuring", "initialPromotion", "initialEnPassant"
    };

    private static final int[] VALUE = {0, 100, 320, 330, 500, 900, 20_000};

    private final int[] gains = new int[64];
    private final int[] moves = new int[64];

    /** The value of the line as the evaluator defines it, valid when {@link #threw} is false. */
    int value;
    /** True when the board raised an exception during the replay (a king was captured); the flags are partial. */
    boolean threw;

    int classify(Board board, int packed) {
        int flags = 0;
        int made = 0;
        threw = false;
        value = 0;
        try {
            int to = Move.to(packed);
            int flag = Move.flag(packed);
            int promotionDelta = switch (flag) {
                case Move.FLAG_PROMO_Q -> VALUE[Piece.Queen] - VALUE[Piece.Pawn];
                case Move.FLAG_PROMO_R -> VALUE[Piece.Rook] - VALUE[Piece.Pawn];
                case Move.FLAG_PROMO_B -> VALUE[Piece.Bishop] - VALUE[Piece.Pawn];
                case Move.FLAG_PROMO_N -> VALUE[Piece.Knight] - VALUE[Piece.Pawn];
                default -> 0;
            };
            if (Move.isPromotion(packed)) {
                flags |= INITIAL_PROMOTION;
            }
            if (Move.isEnPassant(packed)) {
                flags |= INITIAL_EN_PASSANT;
            }
            gains[0] = (Move.isEnPassant(packed) ? VALUE[Piece.Pawn] : VALUE[Piece.type(board.getPiece(to))])
                    + promotionDelta;
            board.makeMove(packed);
            made++;
            moves[0] = packed;
            int count = 1;
            int lastType = Piece.None;
            int side = board.getActiveColor();
            boolean advanced = true;
            while (advanced) {
                advanced = false;
                long excluded = 0L;
                boolean skipped = false;
                while (true) {
                    int from = attacker(board, to, side, excluded);
                    if (from < 0) {
                        break;
                    }
                    int type = Piece.type(board.getPiece(from));
                    boolean promotes = type == Piece.Pawn && (to < 8 || to >= 56);
                    int move = Move.of(from, to, promotes ? Move.FLAG_PROMO_Q : Move.FLAG_NORMAL);
                    int standingValue = VALUE[Piece.type(board.getPiece(to))];
                    boolean legalBefore = legalBeforeLastCapture(board, moves[count - 1], move, side);
                    board.makeMove(move);
                    made++;
                    if (board.isColorKingInCheck(side)) {
                        board.unmakeMove();
                        made--;
                        if (legalBefore) {
                            flags |= PIN_CREATED;
                        }
                        if (type == Piece.King) {
                            flags |= KING_SKIPPED;
                        }
                        if (blocksLine(board, to, side, from)) {
                            flags |= SKIPPED_BLOCKS_LINE;
                        }
                        excluded |= 1L << from;
                        skipped = true;
                        continue;
                    }
                    if (!legalBefore) {
                        flags |= PIN_RELEASED;
                    }
                    if (skipped) {
                        flags |= SKIP_THEN_CAPTURE;
                    }
                    if (promotes) {
                        flags |= PROMOTION_DURING;
                    }
                    gains[count] = standingValue + (promotes ? VALUE[Piece.Queen] - VALUE[Piece.Pawn] : 0);
                    moves[count] = move;
                    count++;
                    lastType = type;
                    advanced = true;
                    break;
                }
                side = side == Piece.White ? Piece.Black : Piece.White;
            }
            if (count >= 3) {
                flags |= DEPTH_THREE;
            }
            if (count >= 2 && lastType == Piece.King) {
                flags |= KING_LAST;
            }
            int reply = 0;
            for (int d = count - 1; d >= 1; d--) {
                reply = Math.max(0, gains[d] - reply);
            }
            value = gains[0] - reply;
        } catch (IllegalStateException kingGone) {
            threw = true;
        } finally {
            for (; made > 0; made--) {
                board.unmakeMove();
            }
        }
        return flags;
    }

    /**
     * Whether {@code candidate} by {@code side} would have been legal in the position before {@code previous}, the
     * capture just made by the other side. The board is left as it was.
     */
    private static boolean legalBeforeLastCapture(Board board, int previous, int candidate, int side) {
        board.unmakeMove();
        boolean legal = true;
        try {
            board.makeMove(candidate);
            try {
                legal = !board.isColorKingInCheck(side);
            } catch (IllegalStateException kingGone) {
                legal = true;
            } finally {
                board.unmakeMove();
            }
        } finally {
            board.makeMove(previous);
        }
        return legal;
    }

    /** Whether lifting the skipped piece off its square would let a further slider of {@code side} attack. */
    private static boolean blocksLine(Board board, int target, int side, int skipped) {
        boolean white = side == Piece.White;
        long rooks = (white ? board.getWhiteRooks() : board.getBlackRooks())
                | (white ? board.getWhiteQueens() : board.getBlackQueens());
        long bishops = (white ? board.getWhiteBishops() : board.getBlackBishops())
                | (white ? board.getWhiteQueens() : board.getBlackQueens());
        long occupancy = board.getAllOccupancy();
        long lifted = occupancy & ~(1L << skipped);
        long now = (MagicBitboards.getRookAttacks(target, occupancy) & rooks)
                | (MagicBitboards.getBishopAttacks(target, occupancy) & bishops);
        long without = (MagicBitboards.getRookAttacks(target, lifted) & rooks)
                | (MagicBitboards.getBishopAttacks(target, lifted) & bishops);
        return (without & ~now & ~(1L << skipped)) != 0;
    }

    /** Least valuable attacker of {@code target} for {@code side}, found piece by piece, or -1. */
    private static int attacker(Board board, int target, int side, long excluded) {
        boolean white = side == Piece.White;
        long occupancy = board.getAllOccupancy();
        long targetBit = 1L << target;
        for (int type = Piece.Pawn; type <= Piece.King; type++) {
            long pieces = (switch (type) {
                case Piece.Pawn -> white ? board.getWhitePawns() : board.getBlackPawns();
                case Piece.Knight -> white ? board.getWhiteKnights() : board.getBlackKnights();
                case Piece.Bishop -> white ? board.getWhiteBishops() : board.getBlackBishops();
                case Piece.Rook -> white ? board.getWhiteRooks() : board.getBlackRooks();
                case Piece.Queen -> white ? board.getWhiteQueens() : board.getBlackQueens();
                default -> white ? board.getWhiteKing() : board.getBlackKing();
            }) & ~excluded;
            for (; pieces != 0; pieces &= pieces - 1) {
                int square = Long.numberOfTrailingZeros(pieces);
                long attacks = switch (type) {
                    case Piece.Pawn -> pawnAttacks(square, white);
                    case Piece.Knight -> AttackTables.KNIGHT_ATTACKS[square];
                    case Piece.Bishop -> MagicBitboards.getBishopAttacks(square, occupancy);
                    case Piece.Rook -> MagicBitboards.getRookAttacks(square, occupancy);
                    case Piece.Queen -> MagicBitboards.getQueenAttacks(square, occupancy);
                    default -> AttackTables.KING_ATTACKS[square];
                };
                if ((attacks & targetBit) != 0) {
                    return square;
                }
            }
        }
        return -1;
    }

    private static long pawnAttacks(int square, boolean white) {
        int row = square / 8;
        int col = square % 8;
        int toRow = white ? row - 1 : row + 1;
        long attacks = 0L;
        if (toRow >= 0 && toRow < 8) {
            if (col > 0) {
                attacks |= 1L << (toRow * 8 + col - 1);
            }
            if (col < 7) {
                attacks |= 1L << (toRow * 8 + col + 1);
            }
        }
        return attacks;
    }
}
