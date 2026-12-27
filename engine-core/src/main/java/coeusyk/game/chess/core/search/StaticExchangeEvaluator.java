package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.bitboard.AttackTables;
import coeusyk.game.chess.core.bitboard.MagicBitboards;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;

/**
 * Static exchange evaluation computed from bitboards, without making or unmaking a move on the board.
 *
 * <p>The values are those of the earlier make/unmake evaluator, which is kept as
 * {@code ReferenceStaticExchangeEvaluator} in the test sources and compared against this class, so the search is
 * unchanged. The rules it reproduces, some of them differing from textbook SEE:
 * <ul>
 *   <li>The exchange is one forced line. Each side recaptures with its least valuable <em>legal</em> attacker, in
 *       the order pawn, knight, bishop, rook, queen, king, and within a type the lowest square index. A side that
 *       can recapture always does so in the line (there is no choice of a more valuable attacker); it only stands
 *       pat in the value, because every level returns {@code max(0, captured - reply)}.</li>
 *   <li>Legality is decided with the real board rules at every level: an attacker whose capture would leave its own
 *       king attacked (a pinned piece leaving its ray, a king stepping onto a defended square, a move that does not
 *       answer a check) is skipped and the next attacker of the same side is tried. A skipped attacker stays on the
 *       board and keeps blocking lines for the rest of that level. Other pieces of the same side stay legal or
 *       illegal as the position changes, so legality is recomputed on the current occupancy at each level.</li>
 *   <li>Piece values are 100, 320, 330, 500, 900 and 20000 for pawn, knight, bishop, rook, queen and king. The
 *       piece that stands on the square is valued by its current type, so a pawn that promoted during the exchange
 *       is worth a queen to the next capturer.</li>
 *   <li>A pawn that captures onto the first or last rank promotes to a queen, adding 800 to that capture, whatever
 *       the board would allow. The initial move may promote to any piece and adds the matching delta once.</li>
 *   <li>En passant exists only for the first capture of the exchange (the board clears the target square after any
 *       capture). Later levels never capture en passant.</li>
 *   <li>Like the old code, the king may be the last attacker into a square only if no enemy piece attacks it after
 *       the move; a king that was itself captured makes the next legality test throw
 *       {@link IllegalStateException}, exactly as the board did.</li>
 * </ul>
 *
 * <p>The state of the exchange is the set of squares whose pieces have left or been taken ({@code removed}) and the
 * type of the piece standing on the target. Nothing is allocated and the board is only read.
 */
public class StaticExchangeEvaluator {
    private static final int[] PIECE_VALUES = {
            0,
            100,
            320,
            330,
            500,
            900,
            20_000
    };

    private static final int QUEEN_PROMOTION_BONUS = PIECE_VALUES[Piece.Queen] - PIECE_VALUES[Piece.Pawn];

    // Square convention: a8=0, h8=7, a1=56, h1=63.
    // FILE_A = column-0 bits (a-file), FILE_H = column-7 bits (h-file).
    private static final long FILE_A = 0x0101010101010101L;
    private static final long FILE_H = 0x8080808080808080L;

    // ==================== Public API (signatures unchanged) ====================

    public int evaluate(Board board, Move move) {
        return evaluate(board, move.pack());
    }

    /** SEE for a packed-int move. Returns 0 for non-captures. */
    public int evaluate(Board board, int packedMove) {
        int to = Move.to(packedMove);
        int flag = Move.flag(packedMove);
        boolean enPassant = flag == Move.FLAG_EN_PASSANT;
        int victim = board.getPiece(to);
        if (!enPassant && victim == Piece.None) {
            return 0;
        }
        int from = Move.from(packedMove);
        int mover = board.getPiece(from);
        int capturedValue = enPassant ? PIECE_VALUES[Piece.Pawn] : PIECE_VALUES[Piece.type(victim)];
        long removed = (1L << from) | (1L << to);
        if (enPassant) {
            removed |= 1L << (Piece.isWhite(mover) ? to + 8 : to - 8);
        }
        int standing = switch (flag) {
            case Move.FLAG_PROMO_Q -> Piece.Queen;
            case Move.FLAG_PROMO_R -> Piece.Rook;
            case Move.FLAG_PROMO_B -> Piece.Bishop;
            case Move.FLAG_PROMO_N -> Piece.Knight;
            default -> Piece.type(mover);
        };
        int promotionDelta = Move.isPromotion(packedMove)
                ? PIECE_VALUES[standing] - PIECE_VALUES[Piece.Pawn] : 0;
        // The side to reply is the one not to move, as after the board made the move.
        int replier = board.getActiveColor() == Piece.White ? Piece.Black : Piece.White;
        int lossByRecaptures = exchange(board, to, replier, removed, standing, -1);
        return capturedValue + promotionDelta - lossByRecaptures;
    }

    /** The gain of a queen promotion to an empty square, less what the other side wins by capturing there. */
    int evaluateQuietQueenPromotion(Board board, int packedMove) {
        int to = Move.to(packedMove);
        int replier = board.getActiveColor() == Piece.White ? Piece.Black : Piece.White;
        long removed = (1L << Move.from(packedMove)) | (1L << to);
        return PIECE_VALUES[Piece.Queen] - PIECE_VALUES[Piece.Pawn]
                - exchange(board, to, replier, removed, Piece.Queen, -1);
    }

    public int evaluateSquareOccupation(Board board, int targetSquare) {
        int occupant = board.getPiece(targetSquare);
        if (occupant == Piece.None) {
            return 0;
        }
        int type = Piece.type(occupant);
        int lossByRecaptures = exchange(board, targetSquare, board.getActiveColor(), 1L << targetSquare, type,
                board.getEpTargetSquare());
        return PIECE_VALUES[type] - lossByRecaptures;
    }

    /**
     * Returns the expected material gain for {@code attackerColor} from starting a
     * capture sequence on {@code targetSquare}, assuming both sides play optimally.
     * Positive = attacker gains material (piece is hanging); 0 = not profitable for attacker.
     *
     * <p>Meant for detecting genuinely hanging pieces: a piece defended only by the king is
     * correctly scored as not hanging when the king recapture is the optimal response (SEE
     * returns 0 for that exchange). No main source calls this method or
     * {@link #evaluateSquareOccupation}; only tests use them.
     */
    public int captureGainFor(Board board, int targetSquare, int attackerColor) {
        // An attacker that is not to move plays the exchange after the turn passes, which clears en passant.
        int epSquare = attackerColor == board.getActiveColor() ? board.getEpTargetSquare() : -1;
        return exchange(board, targetSquare, attackerColor, 1L << targetSquare,
                Piece.type(board.getPiece(targetSquare)), epSquare);
    }

    // ==================== Core SEE: bitboards only ====================

    /**
     * Returns the expected material gain for {@code side} from capturing whatever stands on {@code target}.
     *
     * @param removed  squares whose original piece has moved away or been captured, including the target square
     *                 itself (what stands there is {@code onType})
     * @param onType   type of the piece now on the target square, {@link Piece#None} when it is empty
     * @param epSquare en passant target square for the first capture, -1 when there is none
     */
    private int exchange(Board board, int target, int side, long removed, int onType, int epSquare) {
        boolean white = side == Piece.White;
        long targetBit = 1L << target;
        long live = ~removed;
        long occupancy = (board.getAllOccupancy() & live) | targetBit;
        long excluded = 0L;
        while (true) {
            int found = leastValuableAttacker(board, target, white, live, occupancy, excluded);
            if (found < 0) {
                return 0;
            }
            int from = found & 63;
            int type = found >>> 6;
            long fromBit = 1L << from;

            boolean enPassant = false;
            int promotionBonus = 0;
            int standing = type;
            if (type == Piece.Pawn) {
                if (target == epSquare) {
                    enPassant = true;
                } else if (target < 8 || target >= 56) {
                    // Capturing promotion: assume a queen, the maximum value and the optimal choice.
                    promotionBonus = QUEEN_PROMOTION_BONUS;
                    standing = Piece.Queen;
                }
            }

            long after = removed | fromBit;
            if (enPassant) {
                after |= 1L << (white ? target + 8 : target - 8);
            }

            // The capture is only legal if the capturer's own king is not attacked once it is made.
            int kingSquare;
            if (type == Piece.King) {
                kingSquare = target;
            } else {
                long kings = (white ? board.getWhiteKing() : board.getBlackKing()) & ~after;
                if (kings == 0L) {
                    throw new IllegalStateException("error: could not find king on board");
                }
                kingSquare = Long.numberOfTrailingZeros(kings);
            }
            if (isAttacked(board, kingSquare, !white, ~after, (board.getAllOccupancy() & ~after) | targetBit)) {
                excluded |= fromBit;
                continue;
            }

            int capturedValue = enPassant ? PIECE_VALUES[Piece.Pawn] : PIECE_VALUES[onType];
            int continuation = exchange(board, target, white ? Piece.Black : Piece.White, after, standing, -1);
            return Math.max(0, capturedValue + promotionBonus - continuation);
        }
    }

    /**
     * Returns {@code from | (pieceType << 6)} for the least valuable piece of the side that attacks {@code toSq} and
     * is not in {@code excluded}, or -1 if there is none. Pieces on squares outside {@code live} are gone.
     *
     * <p>Pawn attacks in a8=0 convention: a white pawn at sq attacks sq-9 (not file A) and sq-7 (not file H), a
     * black pawn at sq attacks sq+7 (not file A) and sq+9 (not file H). To find the pawns attacking {@code toSq} the
     * relation is reversed, with logical shifts on the target bit (h1 is bit 63, and an arithmetic shift would
     * sign-extend it and invent a pawn on h2 attacking h1). Sliding rays are only computed once the cheaper pawn and
     * knight attackers have been ruled out.
     */
    private int leastValuableAttacker(Board board, int toSq, boolean white, long live, long occupancy, long excluded) {
        long allowed = live & ~excluded;
        long sqBit = 1L << toSq;

        long sub;
        if (white) {
            sub = ((sqBit & ~FILE_H) << 9 | (sqBit & ~FILE_A) << 7) & board.getWhitePawns() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Pawn << 6);

            sub = AttackTables.KNIGHT_ATTACKS[toSq] & board.getWhiteKnights() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Knight << 6);

            long diagRays = MagicBitboards.getBishopAttacks(toSq, occupancy);
            sub = diagRays & board.getWhiteBishops() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Bishop << 6);

            long rookRays = MagicBitboards.getRookAttacks(toSq, occupancy);
            sub = rookRays & board.getWhiteRooks() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Rook << 6);

            sub = (rookRays | diagRays) & board.getWhiteQueens() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Queen << 6);

            sub = AttackTables.KING_ATTACKS[toSq] & board.getWhiteKing() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.King << 6);
        } else {
            sub = ((sqBit & ~FILE_H) >>> 7 | (sqBit & ~FILE_A) >>> 9) & board.getBlackPawns() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Pawn << 6);

            sub = AttackTables.KNIGHT_ATTACKS[toSq] & board.getBlackKnights() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Knight << 6);

            long diagRays = MagicBitboards.getBishopAttacks(toSq, occupancy);
            sub = diagRays & board.getBlackBishops() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Bishop << 6);

            long rookRays = MagicBitboards.getRookAttacks(toSq, occupancy);
            sub = rookRays & board.getBlackRooks() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Rook << 6);

            sub = (rookRays | diagRays) & board.getBlackQueens() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.Queen << 6);

            sub = AttackTables.KING_ATTACKS[toSq] & board.getBlackKing() & allowed;
            if (sub != 0) return Long.numberOfTrailingZeros(sub) | (Piece.King << 6);
        }
        return -1;
    }

    /**
     * Whether {@code sq} is attacked by a piece of the given colour, with the pieces outside {@code live} gone and
     * {@code occupancy} as the blockers. The same attack rules as {@link Board#isSquareAttackedBy(int, int)}, for a
     * position that is not on the board.
     */
    private boolean isAttacked(Board board, int sq, boolean byWhite, long live, long occupancy) {
        long pawns;
        if (byWhite) {
            if ((MagicBitboards.getRookAttacks(sq, occupancy) & (board.getWhiteRooks() | board.getWhiteQueens()) & live) != 0) return true;
            if ((MagicBitboards.getBishopAttacks(sq, occupancy) & (board.getWhiteBishops() | board.getWhiteQueens()) & live) != 0) return true;
            if ((AttackTables.KNIGHT_ATTACKS[sq] & board.getWhiteKnights() & live) != 0) return true;
            if ((AttackTables.KING_ATTACKS[sq] & board.getWhiteKing() & live) != 0) return true;
            pawns = board.getWhitePawns() & live;
            // White pawns attack diagonally upward (toward smaller indices).
            return ((((pawns & ~FILE_A) >>> 9) | ((pawns & ~FILE_H) >>> 7)) & (1L << sq)) != 0;
        }
        if ((MagicBitboards.getRookAttacks(sq, occupancy) & (board.getBlackRooks() | board.getBlackQueens()) & live) != 0) return true;
        if ((MagicBitboards.getBishopAttacks(sq, occupancy) & (board.getBlackBishops() | board.getBlackQueens()) & live) != 0) return true;
        if ((AttackTables.KNIGHT_ATTACKS[sq] & board.getBlackKnights() & live) != 0) return true;
        if ((AttackTables.KING_ATTACKS[sq] & board.getBlackKing() & live) != 0) return true;
        pawns = board.getBlackPawns() & live;
        // Black pawns attack diagonally downward (toward larger indices).
        return ((((pawns & ~FILE_A) << 7) | ((pawns & ~FILE_H) << 9)) & (1L << sq)) != 0;
    }
}
