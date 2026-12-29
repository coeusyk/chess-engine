package coeusyk.game.chess.core.models;

import coeusyk.game.chess.core.bitboard.AttackTables;
import coeusyk.game.chess.core.bitboard.BitboardPosition;
import coeusyk.game.chess.core.bitboard.MagicBitboards;
import coeusyk.game.chess.core.bitboard.ZobristHash;
import coeusyk.game.chess.core.eval.PieceSquareTables;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.util.*;


public class Board {
    public record NullMoveState(int previousActiveColor, int previousEpTargetSquare, int previousHalfmoveClock,
                                int previousFullMoves, long previousZobristHash, int previousRepetitionFloor) {
    }

    // Inner class to store move undo information for efficient unmake without FEN parsing
    private static class UnmakeInfo {
        int capturedPiece;              // Piece captured on target square (Piece.None if none)
        int capturedEPPiece;            // For en passant: piece captured on EP square
        int previousEpTargetSquare;     // En passant target square before the move
        final boolean[] previousCastlingRights = new boolean[4]; // pre-allocated, filled via arraycopy
        int previousHalfmoveClock;      // Halfmove clock before the move
        int previousFullMoves;          // Full move counter before the move
        long previousZobristHash;       // Current-position hash before the move
        long previousPawnZobristHash;   // Pawn-structure hash before the move
        int packedMove;                // The move encoded as a packed int (Move.of)
        int previousMgScore;            // Incremental material+PST MG score before the move
        int previousEgScore;            // Incremental material+PST EG score before the move

        /** Pool constructor — fields are set via set() before first use. */
        UnmakeInfo() {}

        void set(int packed, int capturedPiece, int capturedEPPiece, int prevEP,
                 boolean[] prevCastling, int prevHalf, int prevFull, long prevZobrist, long prevPawnZobrist,
                 int prevMg, int prevEg) {
            this.packedMove = packed;
            this.capturedPiece = capturedPiece;
            this.capturedEPPiece = capturedEPPiece;
            this.previousEpTargetSquare = prevEP;
            System.arraycopy(prevCastling, 0, this.previousCastlingRights, 0, 4);
            this.previousHalfmoveClock = prevHalf;
            this.previousFullMoves = prevFull;
            this.previousZobristHash = prevZobrist;
            this.previousPawnZobristHash = prevPawnZobrist;
            this.previousMgScore = prevMg;
            this.previousEgScore = prevEg;
        }
    }

    /** Valid move reactions. Checked as a Set to avoid per-call ArrayList allocation. */
    private static final Set<String> VALID_REACTIONS = Set.of(
        "castle-k", "castle-q", "en-passant", "ep-target",
        "promote-q", "promote-r", "promote-b", "promote-n"
    );

    /**
     * Initial length of the undo stack and of the position-key history. Both are pooled to
     * avoid per-node GC pressure, and both grow while the moves of a long game are played.
     *
     * <p>Public: {@code NnueEvaluator} sizes its accumulator stack with it. That stack
     * starts at the search root and holds only search plies, so it does not grow.
     */
    public static final int UNMAKE_POOL_SIZE = 768;

    /** Entries a search can add above the game: 128 plies, one make of a legality check and a margin. */
    private static final int SEARCH_HEADROOM = 160;

    /**
     * When {@code true}, {@link #makeMove} and {@link #unmakeMove} skip recording
     * {@link #movesPlayed} and {@link #boardStates} (expensive FEN generation).
     * Set this before handing the board to the search and restore afterward.
     */
    private boolean searchMode = false;

    /**
     * Search mode is for the moves of a search, which are unmade again. Moves of the game must not be played in it: only
     * a move outside search mode grows the history arrays, so a game played in search mode overflows them.
     */
    public void setSearchMode(boolean enabled) {
        this.searchMode = enabled;
    }

    // Diagnostic count of the make/unmake pairs that move generation runs to verify legality (en passant and castling in
    // the packed generator, the king-exposure check of the list generator). Written only at those two rare sites, never
    // in makeMove, and read by the node accounting of the search as a start-to-end difference.
    private long legalityMakes = 0;

    /**
     * Whether the node accounting diagnostics are on, read once when this class is initialised from
     * {@code -Dvex.nodeAccounting=true} (false by default). A static final, so a default run folds every accounting
     * increment of the search and of move generation away. The property must be set before this class is first used;
     * {@code UciApplication.main} does that for {@code --bench-node-accounting}.
     */
    public static final boolean NODE_ACCOUNTING = Boolean.getBoolean("vex.nodeAccounting");

    public void noteLegalityMake() {
        if (NODE_ACCOUNTING) {
            legalityMakes++;
        }
    }

    public long getLegalityMakes() {
        return legalityMakes;
    }

    // Incrementally maintained material+PST score (white minus black, before tapering).
    // Updated in makeMove, restored in unmakeMove, initialised in recomputeIncrementalScores().
    private int incMgScore = 0;
    private int incEgScore = 0;

    // Bitboard representation (12 piece types: 6 per color)
    private long whitePawns, whiteKnights, whiteBishops, whiteRooks, whiteQueens, whiteKing;
    private long blackPawns, blackKnights, blackBishops, blackRooks, blackQueens, blackKing;
    
    // Occupancy masks
    private long whiteOccupancy, blackOccupancy, allOccupancy;

    // Square-indexed mirror of the bitboards: the piece on each square (the encoding getPiece returns, Piece.None when empty).
    // Written only by setBit, clearBit and initWithFEN; read by getPiece. Checked against the bitboards by
    // pieceArrayMatchesBitboards(), which is for tests only.
    private final int[] pieceOn = new int[64];

    // Attacked-squares bitboards: all squares attacked by each side.
    // Computed lazily on first access after a make/unmake — never during the hot make/unmake call.
    // Eliminates repeated isSquareAttackedBy() calls in hangingPenalty() (~56/eval → bitboard ops).
    private long attackedByWhite, attackedByBlack;
    private boolean attackedSquaresValid = false;

    static final String STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
//    static final String STARTING_FEN = "8/8/5k2/8/p7/P1B5/4K3/8 b - - 0 1";

    private static final long FILE_A = 0x0101010101010101L;
    private static final long FILE_H = 0x8080808080808080L;
    private static final long RANK_8 = 0x00000000000000FFL;
    private static final long RANK_1 = 0xFF00000000000000L;

    // Board Attributes:
    private int activeColor = Piece.White;  // The color to move

    private final boolean[] castlingAvailability = { false, false, false, false };  // First two for white king, other for black king

    private int epTargetSquare = -1;  // The current target square for En Passant
    private int halfmoveClock;  // This takes care of enforcing the 50-move rule (resets after captures and pawn moves)
    private int fullMoves = 1;  // Starts at 1 and updates after black's move
    
    // Zobrist hash for the current position
    private long zobristHash;

    // Zobrist hash of the pawn structure only (both colors' pawns by square). Maintained incrementally in
    // makeMove, restored from the undo record in unmakeMove, unchanged by null moves, initialised in
    // initWithFEN. Always equal to recomputePawnZobristHash().
    private long pawnZobristHash;

    // Moves made until current position:
    public ArrayList<Move> movesPlayed = new ArrayList<>();
    public ArrayList<String> boardStates = new ArrayList<>();  // Storing the states of the board
    // Zobrist hash history — long[] stack to avoid autoboxing overhead of ArrayList<Long>.
    // Always as long as unmakePool: one entry per make, cleared on initWithFEN.
    private long[] zobristStack = new long[UNMAKE_POOL_SIZE];
    private int zobristSP = 0;
    private int searchRootIndex;
    private int repetitionFloor;

    // Pre-allocated pool of UnmakeInfo objects — reused per make/unmake to avoid GC pressure.
    // unmakeSP is the next-free index (stack pointer). Pool entries are filled via set().
    private UnmakeInfo[] unmakePool = new UnmakeInfo[UNMAKE_POOL_SIZE];
    private int unmakeSP = 0;

    public Board() {
        initUnmakePool();
        initWithFEN(STARTING_FEN);

        if (!boardStates.contains(STARTING_FEN)) {
            boardStates.add(STARTING_FEN);
        }
    }

    public Board(String fenString) {
        initUnmakePool();
        initWithFEN(fenString);

        if (!boardStates.contains(fenString)) {
            boardStates.add(fenString);
        }
    }

    /** Captures a played position and its reversible history for independent search workers. */
    public SearchSnapshot snapshotForSearch() {
        int first = Math.max(repetitionFloor, zobristSP - 1 - Math.max(0, halfmoveClock));
        return new SearchSnapshot(toFen(), Arrays.copyOfRange(zobristStack, first, zobristSP));
    }

    public static final class SearchSnapshot {
        private final String fen;
        private final long[] history;

        private SearchSnapshot(String fen, long[] history) {
            this.fen = fen;
            this.history = history;
        }

        public Board newBoard() {
            Board board = new Board(fen);
            // The history of a long reversible stretch leaves less than a search in the initial arrays.
            board.reserveHistory(history.length + SEARCH_HEADROOM);
            if (history.length > 0) {
                System.arraycopy(history, 0, board.zobristStack, 0, history.length);
                board.zobristSP = history.length;
            }
            board.setSearchMode(true);
            board.markSearchRoot();
            return board;
        }
    }

    public void markSearchRoot() {
        searchRootIndex = zobristSP - 1;
    }

    private void initUnmakePool() {
        for (int i = 0; i < UNMAKE_POOL_SIZE; i++) {
            unmakePool[i] = new UnmakeInfo();
        }
    }

    /** Grows both history arrays to at least {@code needed} entries. A move in search mode never calls it. */
    private void reserveHistory(int needed) {
        int size = unmakePool.length;
        if (needed <= size) {
            return;
        }
        int grown = Math.max(needed, 2 * size);
        zobristStack = Arrays.copyOf(zobristStack, grown);
        unmakePool = Arrays.copyOf(unmakePool, grown);
        for (int i = size; i < grown; i++) {
            unmakePool[i] = new UnmakeInfo();
        }
    }

    // Initializing the board with a FEN string:
    private void initWithFEN(String fenString) {
        if (fenString == null || fenString.isBlank()) {
            throw new InvalidFenException("fen is required");
        }

        // Clearing all bitboards
        whitePawns = whiteKnights = whiteBishops = whiteRooks = whiteQueens = whiteKing = 0L;
        blackPawns = blackKnights = blackBishops = blackRooks = blackQueens = blackKing = 0L;
        whiteOccupancy = blackOccupancy = allOccupancy = 0L;
        Arrays.fill(pieceOn, Piece.None);
        zobristSP = 0;

        String[] fenFields = fenString.split(" ");

        if (fenFields.length != 6) {
            throw new InvalidFenException("expected appropriate FEN String (\"<position> <color-to-move> <castling-availability> <en-passant-target-square> <halfmove-clock> <full-move>\")");
        }

        checkPiecePlacementShape(fenFields[0]);
        String piecePositions = String.join("", fenFields[0].split("/"));
        String[] boardInformation = Arrays.copyOfRange(fenFields, 1, fenFields.length);

        // Double brace initialisation:
        Map<Character, Integer> pieceChars = new HashMap<>() {{
           put('p', Piece.Pawn); put('n', Piece.Knight);
           put('b', Piece.Bishop); put('r', Piece.Rook);
           put('q', Piece.Queen); put('k', Piece.King);
        }};

        Map<Character, Integer> castlingChars = new HashMap<>() {{
            put('K', 0); put('Q', 1);
            put('k', 2); put('q', 3);
        }};

        // Initializing the position:
        int index = 0;

        for (char ch : piecePositions.toCharArray()) {
            int value = Piece.Black;

            if (Character.isDigit(ch)) {
                index += Character.getNumericValue(ch);
            } else {
                boolean white = ch >= 'A' && ch <= 'Z';
                if (white) {
                    value = Piece.White;
                }

                Integer pieceType = pieceChars.get(white ? Character.toLowerCase(ch) : ch);
                if (pieceType == null) {
                    throw new InvalidFenException("Invalid FEN piece character '" + ch + "'");
                }
                long bit = 1L << index;
                pieceOn[index] = value | pieceType;

                // Set piece in appropriate bitboard
                if (value == Piece.White) {
                    switch (pieceType) {
                        case Piece.Pawn -> whitePawns |= bit;
                        case Piece.Knight -> whiteKnights |= bit;
                        case Piece.Bishop -> whiteBishops |= bit;
                        case Piece.Rook -> whiteRooks |= bit;
                        case Piece.Queen -> whiteQueens |= bit;
                        case Piece.King -> whiteKing |= bit;
                    }
                } else {
                    switch (pieceType) {
                        case Piece.Pawn -> blackPawns |= bit;
                        case Piece.Knight -> blackKnights |= bit;
                        case Piece.Bishop -> blackBishops |= bit;
                        case Piece.Rook -> blackRooks |= bit;
                        case Piece.Queen -> blackQueens |= bit;
                        case Piece.King -> blackKing |= bit;
                    }
                }
                
                index++;
            }
        }

        // Recompute occupancy masks
        recomputeOccupancies();

        // Initialising the active color:
        if (boardInformation[0].equals("b")){
            activeColor = Piece.Black;
        } else if (boardInformation[0].equals("w")) {
            activeColor = Piece.White;
        } else {
            throw new InvalidFenException(
                    String.format("expected appropriate active color ('w' or 'b'); got '%s'", boardInformation[0])
            );
        }

        // Initializing the castling availability:
        if (!boardInformation[1].equals("-")) {
            String validCAChars = "KQkq";

            for (int i = 0; i < boardInformation[1].length(); i++) {
                if (validCAChars.indexOf(boardInformation[1].charAt(i)) != -1) {
                    castlingAvailability[castlingChars.get(boardInformation[1].charAt(i))] = true;
                } else {
                    throw new InvalidFenException(
                            String.format("expected appropriate castling availability ('K', 'Q', 'k', and 'q'); " +
                                    "got '%s'", boardInformation[1].charAt(i))
                    );
                }
            }
        }

        // Initializing the En Passant Target Square:
        if (!boardInformation[2].equals("-")) {
            checkEPTargetSquare(boardInformation[2]);

            int file = boardInformation[2].charAt(0) - 'a';
            int rank = Character.getNumericValue(boardInformation[2].charAt(1));
            epTargetSquare = (8 - rank) * 8 + file;
        }

        try {
            halfmoveClock = Integer.parseInt(boardInformation[3]);
            fullMoves = Integer.parseInt(boardInformation[4]);
        } catch (NumberFormatException e) {
            throw new InvalidFenException("FEN move counters must be integers", e);
        }

        // Adding the current FEN to the board states (only if it doesn't exist beforehand):
        if (!boardStates.contains(fenString)) {
            boardStates.add(fenString);
        }
        
        // Compute Zobrist hash for the initial position
        zobristHash = recomputeZobristHash();
        pawnZobristHash = recomputePawnZobristHash();
        zobristStack[zobristSP++] = zobristHash;

        // Initialize incremental material+PST scores from the FEN position
        recomputeIncrementalScores();
        // Attacked-squares are computed lazily on first access; no init call needed.
    }

    // Function for obtaining the FEN string of the current position (for storing states of the board):
    private String getCurrentFEN() {
        StringBuilder fenString = new StringBuilder();

        Map<Integer, Character> pieceChars = new HashMap<>() {{
           put(Piece.Pawn, 'p'); put(Piece.Knight, 'n');
           put(Piece.Bishop, 'b'); put(Piece.Rook, 'r');
           put(Piece.Queen, 'q'); put(Piece.King, 'k');
        }};

        Map<Integer, String> castlingChars = new HashMap<>() {{
            put(0, "K"); put(1, "Q");
            put(2, "k"); put(3, "q");
        }};

        // Obtaining the current position of the board in a FEN format:
        int currentRank = 1;
        int rankEmptySquares = 0;  // The number of consecutive squares which are empty in one rank

        for (int index = 0; index < 64; index++) {
            if ((index / 8) + 1 > currentRank) {
                currentRank++;

                if (rankEmptySquares > 0) {
                    fenString.append(rankEmptySquares);
                    rankEmptySquares = 0;
                }

                fenString.append("/");
            }

            int piece = getPiece(index);
            if (piece == Piece.None) {
                rankEmptySquares++;
            } else {
                if (rankEmptySquares > 0) {
                    fenString.append(rankEmptySquares);
                    rankEmptySquares = 0;
                }

                int pieceType = Piece.type(piece);
                char pieceChar = pieceChars.get(pieceType);

                if (Piece.isWhite(piece)) {
                    fenString.append(Character.toUpperCase(pieceChar));
                } else {
                    fenString.append(pieceChar);
                }
            }
        }

        if (rankEmptySquares > 0) {
            fenString.append(rankEmptySquares);
            rankEmptySquares = 0;
        }

        fenString.append(" ");

        // Adding the active color field:
        fenString.append((Piece.isBlack(activeColor)) ? "b" : "w");
        fenString.append(" ");

        // Adding the castling availability field:
        boolean castlingExists = false;

        for (int index = 0; index < castlingAvailability.length; index++) {
            if (castlingAvailability[index]) {
                fenString.append(castlingChars.get(index));
                castlingExists = true;
            }
        }

        if (!castlingExists) fenString.append("-");

        fenString.append(" ");

        // Adding the En Passant Target Square:
        if (epTargetSquare == -1) {
            fenString.append("-");
        } else {
            fenString.append(getChessSquare(epTargetSquare));
        }

        fenString.append(" ");

        // Adding HalfMove Clock field:
        fenString.append(halfmoveClock);
        fenString.append(" ");

        // Adding Full Moves field:
        fenString.append(fullMoves);

        return new String(fenString);
    }

    /**
     * Validates whether the provided FEN represents a legal chess position.
     *
     * <p>This performs stricter checks than basic FEN parsing:
     * exactly one king per side, no pawns on first/eighth rank,
     * an en passant square that is empty and on the rank the side to move can capture on,
     * kings not adjacent, and check-state consistency with side-to-move.
     */
    public static boolean isLegalFen(String fenString) {
        try {
            Board board = new Board(fenString);

            if (Long.bitCount(board.whiteKing) != 1 || Long.bitCount(board.blackKing) != 1) {
                return false;
            }

            long allPawns = board.whitePawns | board.blackPawns;
            if ((allPawns & (RANK_1 | RANK_8)) != 0L) {
                return false;
            }

            // The en passant square is the empty one a double pawn push passed over: rank 6 with White to move,
            // rank 3 with Black. Elsewhere a capture onto it can leave a pawn on a back rank or take a king.
            int ep = board.epTargetSquare;
            if (ep >= 0 && (ep / 8 != (Piece.isWhite(board.activeColor) ? 2 : 5)
                    || (board.allOccupancy & (1L << ep)) != 0L)) {
                return false;
            }

            int whiteKingSquare = Long.numberOfTrailingZeros(board.whiteKing);
            int blackKingSquare = Long.numberOfTrailingZeros(board.blackKing);
            if ((AttackTables.KING_ATTACKS[whiteKingSquare] & (1L << blackKingSquare)) != 0L) {
                return false;
            }

            boolean whiteInCheck = board.isSquareAttackedBy(whiteKingSquare, Piece.Black);
            boolean blackInCheck = board.isSquareAttackedBy(blackKingSquare, Piece.White);

            if (whiteInCheck && blackInCheck) {
                return false;
            }

            // In a legal position, the side that just moved cannot have left its own king in check.
            if (Piece.isWhite(board.activeColor) && blackInCheck) {
                return false;
            }
            if (Piece.isBlack(board.activeColor) && whiteInCheck) {
                return false;
            }

            return true;
        } catch (RuntimeException ignored) {
            return false;
        }
    }

    private void checkEPTargetSquare(String epts) {
        if (epts.length() != 2) {
            throw new InvalidFenException("expected a valid square (length 2 : <file><rank>); got string of length " + epts.length());
        }

        char firstChar = epts.charAt(0);
        char secondChar = epts.charAt(1);

        if (!Character.isAlphabetic(firstChar)) {
            throw new InvalidFenException("expected a valid file (a to h)");
        } else if (!Character.isLowerCase(firstChar)) {
            throw new InvalidFenException("expected a valid file (lowercase)");
        }

        if (!Character.isDigit(secondChar)) {
            throw new InvalidFenException("expected a valid rank (digits)");
        }

        // The square index is computed from file and rank, so both must lie on the board.
        if (firstChar > 'h') {
            throw new InvalidFenException("expected a valid file (a to h)");
        }
        if (secondChar < '1' || secondChar > '8') {
            throw new InvalidFenException("expected a valid rank (1 to 8)");
        }
    }

    // Eight ranks, each exactly eight squares wide. Without this the flattened piece string let a short or
    // long rank slide pieces onto the wrong squares, or past square 63, where the bit shift silently wraps.
    private static void checkPiecePlacementShape(String placement) {
        String[] ranks = placement.split("/", -1);
        if (ranks.length != 8) {
            throw new InvalidFenException("expected 8 ranks in the piece placement; got " + ranks.length);
        }
        for (String rank : ranks) {
            int width = 0;
            for (char ch : rank.toCharArray()) {
                if (ch >= '1' && ch <= '8') {
                    width += ch - '0';
                } else if ("pnbrqkPNBRQK".indexOf(ch) >= 0) {
                    width++;
                } else {
                    throw new InvalidFenException("Invalid FEN piece character '" + ch + "'");
                }
            }
            if (width != 8) {
                throw new InvalidFenException("expected every rank to cover 8 squares; got '" + rank + "'");
            }
        }
    }

    // ==================== Bitboard Helper Methods ====================
    
    private void recomputeOccupancies() {
        whiteOccupancy = whitePawns | whiteKnights | whiteBishops | whiteRooks | whiteQueens | whiteKing;
        blackOccupancy = blackPawns | blackKnights | blackBishops | blackRooks | blackQueens | blackKing;
        allOccupancy = whiteOccupancy | blackOccupancy;
    }

    /**
     * Computes attacked-squares bitboards from scratch using current occupancy.
     * Called lazily by getAttackedByWhite()/getAttackedByBlack() — only when evaluate()
     * actually needs them, not on every make/unmake.
     */
    private void recomputeAttackedSquares() {
        long occ = allOccupancy;

        // White attacks
        long wa = 0L;
        long temp = whiteRooks | whiteQueens;
        while (temp != 0) { int sq = Long.numberOfTrailingZeros(temp); wa |= MagicBitboards.getRookAttacks(sq, occ);   temp &= temp - 1; }
        temp = whiteBishops | whiteQueens;
        while (temp != 0) { int sq = Long.numberOfTrailingZeros(temp); wa |= MagicBitboards.getBishopAttacks(sq, occ); temp &= temp - 1; }
        temp = whiteKnights;
        while (temp != 0) { int sq = Long.numberOfTrailingZeros(temp); wa |= AttackTables.KNIGHT_ATTACKS[sq];          temp &= temp - 1; }
        if (whiteKing != 0L) wa |= AttackTables.KING_ATTACKS[Long.numberOfTrailingZeros(whiteKing)];
        wa |= ((whitePawns & ~FILE_A) >> 9) | ((whitePawns & ~FILE_H) >> 7);
        attackedByWhite = wa;

        // Black attacks
        long ba = 0L;
        temp = blackRooks | blackQueens;
        while (temp != 0) { int sq = Long.numberOfTrailingZeros(temp); ba |= MagicBitboards.getRookAttacks(sq, occ);   temp &= temp - 1; }
        temp = blackBishops | blackQueens;
        while (temp != 0) { int sq = Long.numberOfTrailingZeros(temp); ba |= MagicBitboards.getBishopAttacks(sq, occ); temp &= temp - 1; }
        temp = blackKnights;
        while (temp != 0) { int sq = Long.numberOfTrailingZeros(temp); ba |= AttackTables.KNIGHT_ATTACKS[sq];          temp &= temp - 1; }
        if (blackKing != 0L) ba |= AttackTables.KING_ATTACKS[Long.numberOfTrailingZeros(blackKing)];
        ba |= ((blackPawns & ~FILE_A) << 7) | ((blackPawns & ~FILE_H) << 9);
        attackedByBlack = ba;
        attackedSquaresValid = true;
    }

    public long getAttackedByWhite() {
        if (!attackedSquaresValid) recomputeAttackedSquares();
        return attackedByWhite;
    }
    public long getAttackedByBlack() {
        if (!attackedSquaresValid) recomputeAttackedSquares();
        return attackedByBlack;
    }

    /**
     * Adjusts the incremental material+PST scores when a piece is added (delta=+1) or
     * removed (delta=-1) from the given square. White pieces contribute positively;
     * black pieces contribute negatively (scores are from White's perspective).
     */
    private void incAdjust(int piece, int square, int delta) {
        int type = Piece.type(piece);
        boolean white = Piece.isWhite(piece);
        int pstSq = white ? square : (square ^ 56);
        int mg = PieceSquareTables.MG_MATERIAL[type] + PieceSquareTables.mg(type, pstSq);
        int eg = PieceSquareTables.EG_MATERIAL[type] + PieceSquareTables.eg(type, pstSq);
        if (white) {
            incMgScore += delta * mg;
            incEgScore += delta * eg;
        } else {
            incMgScore -= delta * mg;
            incEgScore -= delta * eg;
        }
    }

    /** Recomputes incMgScore/incEgScore from scratch by iterating all 12 bitboards. */
    private void recomputeIncrementalScores() {
        incMgScore = 0;
        incEgScore = 0;
        accumBitboard(whitePawns,   Piece.White | Piece.Pawn);
        accumBitboard(whiteKnights, Piece.White | Piece.Knight);
        accumBitboard(whiteBishops, Piece.White | Piece.Bishop);
        accumBitboard(whiteRooks,   Piece.White | Piece.Rook);
        accumBitboard(whiteQueens,  Piece.White | Piece.Queen);
        accumBitboard(whiteKing,    Piece.White | Piece.King);
        accumBitboard(blackPawns,   Piece.Black | Piece.Pawn);
        accumBitboard(blackKnights, Piece.Black | Piece.Knight);
        accumBitboard(blackBishops, Piece.Black | Piece.Bishop);
        accumBitboard(blackRooks,   Piece.Black | Piece.Rook);
        accumBitboard(blackQueens,  Piece.Black | Piece.Queen);
        accumBitboard(blackKing,    Piece.Black | Piece.King);
    }

    private void accumBitboard(long bb, int piece) {
        while (bb != 0) {
            int sq = Long.numberOfTrailingZeros(bb);
            incAdjust(piece, sq, +1);
            bb &= bb - 1;
        }
    }
    
    private long recomputeZobristHash() {
        long hash = 0L;
        
        // XOR in all piece-square keys
        for (int square = 0; square < 64; square++) {
            int piece = pieceOn[square];
            if (piece != Piece.None) {
                hash ^= ZobristHash.getKeyForPieceSquare(piece, square);
            }
        }
        
        // XOR in side-to-move
        if (Piece.isBlack(activeColor)) {
            hash ^= ZobristHash.getKeyForBlackToMove();
        }
        
        // XOR in castling rights
        hash ^= ZobristHash.getKeyForCastlingRights(castlingAvailabilityToInt());
        
        // XOR in en passant file only when an actual EP capture is legal for the side to move.
        // This ensures positions with the same pieces/rights but unreachable EP hash the same
        // (important for correct threefold-repetition detection).
        if (epTargetSquare >= 0 && isEnPassantCapturePossible(activeColor)) {
            hash ^= ZobristHash.getKeyForEnPassantFile(epTargetSquare % 8);
        }
        
        return hash;
    }
    
    /**
     * Returns true if the side given by {@code capturingColor} has a pawn that can capture
     * en passant at the current {@code epTargetSquare}.
     *
     * <p>This is used to make the Zobrist hash EP-aware only when a capture is actually legal,
     * which avoids false non-repetitions in threefold-repetition detection.</p>
     */
    private boolean isEnPassantCapturePossible(int capturingColor) {
        boolean white = Piece.isWhite(capturingColor);
        if (epTargetSquare / 8 != (white ? 2 : 5)) return false;
        int opponent = white ? Piece.Black : Piece.White;
        int capturedSquare = epTargetSquare + (white ? 8 : -8);
        long enemyPawns = white ? blackPawns : whitePawns;
        long friendlyPawns = white ? whitePawns : blackPawns;
        long captured = 1L << capturedSquare;
        long target = 1L << epTargetSquare;
        if ((enemyPawns & captured) == 0 || (allOccupancy & target) != 0) return false;

        int file = capturedSquare % 8;
        long adjacent = (file > 0 ? captured >>> 1 : 0) | (file < 7 ? captured << 1 : 0);
        long candidates = adjacent & friendlyPawns;
        while (candidates != 0) {
            long pawn = Long.lowestOneBit(candidates);
            long afterCapture = (allOccupancy & ~(pawn | captured)) | target;
            if (!isSquareAttackedBy(getKingSquare(capturingColor), opponent, afterCapture, enemyPawns & ~captured)) {
                return true;
            }
            candidates ^= pawn;
        }
        return false;
    }

    private int castlingAvailabilityToInt() {
        int rights = 0;
        if (castlingAvailability[0]) rights |= 0x1; // White kingside
        if (castlingAvailability[1]) rights |= 0x2; // White queenside
        if (castlingAvailability[2]) rights |= 0x4; // Black kingside
        if (castlingAvailability[3]) rights |= 0x8; // Black queenside
        return rights;
    }
    
    private long getBitboard(int pieceType, int color) {
        if (color == Piece.White) {
            return switch (pieceType) {
                case Piece.Pawn -> whitePawns;
                case Piece.Knight -> whiteKnights;
                case Piece.Bishop -> whiteBishops;
                case Piece.Rook -> whiteRooks;
                case Piece.Queen -> whiteQueens;
                case Piece.King -> whiteKing;
                default -> 0L;
            };
        } else {
            return switch (pieceType) {
                case Piece.Pawn -> blackPawns;
                case Piece.Knight -> blackKnights;
                case Piece.Bishop -> blackBishops;
                case Piece.Rook -> blackRooks;
                case Piece.Queen -> blackQueens;
                case Piece.King -> blackKing;
                default -> 0L;
            };
        }
    }
    
    private void setBitboard(int pieceType, int color, long bitboard) {
        if (color == Piece.White) {
            switch (pieceType) {
                case Piece.Pawn -> whitePawns = bitboard;
                case Piece.Knight -> whiteKnights = bitboard;
                case Piece.Bishop -> whiteBishops = bitboard;
                case Piece.Rook -> whiteRooks = bitboard;
                case Piece.Queen -> whiteQueens = bitboard;
                case Piece.King -> whiteKing = bitboard;
            }
        } else {
            switch (pieceType) {
                case Piece.Pawn -> blackPawns = bitboard;
                case Piece.Knight -> blackKnights = bitboard;
                case Piece.Bishop -> blackBishops = bitboard;
                case Piece.Rook -> blackRooks = bitboard;
                case Piece.Queen -> blackQueens = bitboard;
                case Piece.King -> blackKing = bitboard;
            }
        }
    }
    
    private void setBit(int square, int piece) {
        long bit = 1L << square;
        int pieceType = Piece.type(piece);
        int color = Piece.color(piece);
        long bb = getBitboard(pieceType, color);
        setBitboard(pieceType, color, bb | bit);
        pieceOn[square] = piece;
    }
    
    private void clearBit(int square, int piece) {
        long bit = 1L << square;
        int pieceType = Piece.type(piece);
        int color = Piece.color(piece);
        long bb = getBitboard(pieceType, color);
        setBitboard(pieceType, color, bb & ~bit);
        pieceOn[square] = Piece.None;
    }

    /**
     * Test-only consistency check: whether the square-indexed array agrees with the bitboards on all 64 squares.
     * Not called from any production path.
     */
    boolean pieceArrayMatchesBitboards() {
        for (int square = 0; square < 64; square++) {
            if (pieceOn[square] != getPieceFromBitboards(square)) return false;
        }
        return true;
    }

    /** The reference scan of the 12 bitboards that {@link #getPiece} used before the array. Kept for tests only. */
    int getPieceFromBitboards(int square) {
        long bit = 1L << square;
        
        // Check white pieces
        if ((whitePawns & bit) != 0) return Piece.White | Piece.Pawn;
        if ((whiteKnights & bit) != 0) return Piece.White | Piece.Knight;
        if ((whiteBishops & bit) != 0) return Piece.White | Piece.Bishop;
        if ((whiteRooks & bit) != 0) return Piece.White | Piece.Rook;
        if ((whiteQueens & bit) != 0) return Piece.White | Piece.Queen;
        if ((whiteKing & bit) != 0) return Piece.White | Piece.King;
        
        // Check black pieces
        if ((blackPawns & bit) != 0) return Piece.Black | Piece.Pawn;
        if ((blackKnights & bit) != 0) return Piece.Black | Piece.Knight;
        if ((blackBishops & bit) != 0) return Piece.Black | Piece.Bishop;
        if ((blackRooks & bit) != 0) return Piece.Black | Piece.Rook;
        if ((blackQueens & bit) != 0) return Piece.Black | Piece.Queen;
        if ((blackKing & bit) != 0) return Piece.Black | Piece.King;
        
        return Piece.None;
    }
    
    // ==================== End Bitboard Helper Methods ====================

    // Move to make after list of moves are sent to the client and the move made is reported back to the server:
    public void makeMove(Move move) {
        // Preserve the old validation contract before delegating to the int path.
        if (move.reaction != null && !VALID_REACTIONS.contains(move.reaction)) {
            throw new IllegalArgumentException("invalid move reaction : does not exist");
        }
        makeMove(move.pack());
    }

    /**
     * Primary make-move implementation using a packed int move encoding (no heap allocation).
     * The encoding is: bits 0-5 = from, bits 6-11 = to, bits 12-15 = flag (Move.FLAG_*).
     * Called by the search hot path and by the legacy makeMove(Move) delegate.
     */
    public void makeMove(int packed) {
        int startSquare = Move.from(packed);
        int targetSquare = Move.to(packed);
        int flag = Move.flag(packed);

        int movingPiece = getPiece(startSquare);
        int capturedPiece = getPiece(targetSquare);
        int capturedEPPiece = Piece.None;
        boolean isCapture = capturedPiece != Piece.None;
        int newEpTargetSquare = -1;
        int pieceOnTarget = movingPiece;

        // Save undo information before modifying the board (reuse pooled object — no allocation)
        UnmakeInfo unmakeInfo = unmakePool[unmakeSP++];
        unmakeInfo.set(packed, capturedPiece, capturedEPPiece,
                epTargetSquare, castlingAvailability, halfmoveClock, fullMoves,
                zobristHash, pawnZobristHash,
                incMgScore, incEgScore);

        // Update Zobrist hash for side-to-move
        zobristHash ^= ZobristHash.getKeyForBlackToMove();

        // Save old castling rights for hash
        int oldCastlingRights = castlingAvailabilityToInt();

        if (epTargetSquare >= 0 && isEnPassantCapturePossible(activeColor)) {
            zobristHash ^= ZobristHash.getKeyForEnPassantFile(epTargetSquare % 8);
        }

        switch (flag) {
            case Move.FLAG_CASTLING_K -> {
                int rookSquare = startSquare + 3;
                int rookPiece = getPiece(rookSquare);
                zobristHash ^= ZobristHash.getKeyForPieceSquare(rookPiece, rookSquare);
                incAdjust(rookPiece, rookSquare, -1);       // rook leaves source
                castlingReaction(rookSquare, false);
                zobristHash ^= ZobristHash.getKeyForPieceSquare(rookPiece, rookSquare - 2);
                incAdjust(rookPiece, rookSquare - 2, +1);   // rook arrives at destination
            }
            case Move.FLAG_CASTLING_Q -> {
                int rookSquare = startSquare - 4;
                int rookPiece = getPiece(rookSquare);
                zobristHash ^= ZobristHash.getKeyForPieceSquare(rookPiece, rookSquare);
                incAdjust(rookPiece, rookSquare, -1);       // rook leaves source
                castlingReaction(rookSquare, false);
                zobristHash ^= ZobristHash.getKeyForPieceSquare(rookPiece, rookSquare + 3);
                incAdjust(rookPiece, rookSquare + 3, +1);   // rook arrives at destination
            }
            case Move.FLAG_EN_PASSANT -> {
                int captureSquare = Piece.isWhite(movingPiece) ? targetSquare + 8 : targetSquare - 8;
                capturedEPPiece = getPiece(captureSquare);
                unmakeInfo.capturedEPPiece = capturedEPPiece;
                zobristHash ^= ZobristHash.getKeyForPieceSquare(capturedEPPiece, captureSquare);
                pawnZobristHash ^= ZobristHash.getKeyForPieceSquare(capturedEPPiece, captureSquare); // always a pawn
                clearBit(captureSquare, capturedEPPiece);
                incAdjust(capturedEPPiece, captureSquare, -1); // captured EP pawn removed
                isCapture = true;
            }
            case Move.FLAG_EP_TARGET -> {
                newEpTargetSquare = Piece.isWhite(movingPiece) ? targetSquare + 8 : targetSquare - 8;
            }
            case Move.FLAG_PROMO_Q -> pieceOnTarget = Piece.color(movingPiece) | Piece.Queen;
            case Move.FLAG_PROMO_R -> pieceOnTarget = Piece.color(movingPiece) | Piece.Rook;
            case Move.FLAG_PROMO_B -> pieceOnTarget = Piece.color(movingPiece) | Piece.Bishop;
            case Move.FLAG_PROMO_N -> pieceOnTarget = Piece.color(movingPiece) | Piece.Knight;
        }

        // Clear captured piece if any
        if (capturedPiece != Piece.None) {
            zobristHash ^= ZobristHash.getKeyForPieceSquare(capturedPiece, targetSquare);
            pawnZobristHash ^= pawnKey(capturedPiece, targetSquare);
            clearBit(targetSquare, capturedPiece);
            incAdjust(capturedPiece, targetSquare, -1);  // captured piece removed
        }

        // Remove piece from source square
        zobristHash ^= ZobristHash.getKeyForPieceSquare(movingPiece, startSquare);
        pawnZobristHash ^= pawnKey(movingPiece, startSquare);
        clearBit(startSquare, movingPiece);
        incAdjust(movingPiece, startSquare, -1);         // moving piece vacates source

        // Place piece at target square (promotion can change piece type)
        zobristHash ^= ZobristHash.getKeyForPieceSquare(pieceOnTarget, targetSquare);
        pawnZobristHash ^= pawnKey(pieceOnTarget, targetSquare);   // 0 for a promotion piece
        setBit(targetSquare, pieceOnTarget);
        incAdjust(pieceOnTarget, targetSquare, +1);      // piece appears at target

        updateCastlingAvailabilityForMove(movingPiece, startSquare, capturedPiece, targetSquare);

        // Changing the active color after the move is made:
        if (Piece.isWhite(activeColor)) {
            activeColor = Piece.Black;
        } else {
            activeColor = Piece.White;
            fullMoves++;
        }

        // Updating the halfmove clock:
        if ((Piece.type(movingPiece) == Piece.Pawn) || isCapture) {
            halfmoveClock = 0;
        } else {
            halfmoveClock++;
        }

        // Update hash for castling rights if they changed
        int newCastlingRights = castlingAvailabilityToInt();
        if (oldCastlingRights != newCastlingRights) {
            zobristHash ^= ZobristHash.getKeyForCastlingRights(oldCastlingRights);
            zobristHash ^= ZobristHash.getKeyForCastlingRights(newCastlingRights);
        }

        // Update occupancy masks; invalidate lazy attacked-squares cache.
        recomputeOccupancies();
        epTargetSquare = newEpTargetSquare;
        if (epTargetSquare >= 0 && isEnPassantCapturePossible(activeColor)) {
            zobristHash ^= ZobristHash.getKeyForEnPassantFile(epTargetSquare % 8);
        }
        attackedSquaresValid = false;

        if (!searchMode) {
            // A move outside search mode leaves room for a whole search above it (#596).
            reserveHistory(zobristSP + 1 + SEARCH_HEADROOM);
            movesPlayed.add(new Move(startSquare, targetSquare, Move.reactionOf(packed)));
            boardStates.add(getCurrentFEN());
        }
        zobristStack[zobristSP++] = zobristHash;
    }

    /**
     * Returns the piece captured by the most recently made move ({@link Piece#None} if
     * none), or by the not-yet-unmade move at the top of the undo stack more generally.
     * Valid only between a {@link #makeMove(int)} call returning and the matching
     * {@link #unmakeMove()} — the same window {@code Searcher}'s make/unmake sites
     * already observe for lifecycle hooks. Reads the existing pooled undo record;
     * allocates nothing.
     */
    public int lastCapturedPiece() {
        return unmakePool[unmakeSP - 1].capturedPiece;
    }

    // Reversing the latest move made using efficient bitboard operations:
    public void unmakeMove() {
        if (unmakeSP == 0) {
            throw new IllegalStateException("tried to unmake move when no move was made yet");
        }

        UnmakeInfo undoInfo = unmakePool[--unmakeSP];

        // Restore incremental material+PST scores before any bitboard changes
        incMgScore = undoInfo.previousMgScore;
        incEgScore = undoInfo.previousEgScore;
        int packed = undoInfo.packedMove;
        int startSquare = Move.from(packed);
        int targetSquare = Move.to(packed);
        int flag = Move.flag(packed);

        int movingPiece = getPiece(targetSquare);
        int pieceAtStartAfterUnmake = Move.isPromotion(packed)
            ? (Piece.color(movingPiece) | Piece.Pawn)
            : movingPiece;

        // Remove piece from target square
        clearBit(targetSquare, movingPiece);

        // Place piece back at source square
        setBit(startSquare, pieceAtStartAfterUnmake);

        // Restore captured piece if any
        if (undoInfo.capturedPiece != Piece.None) {
            setBit(targetSquare, undoInfo.capturedPiece);
        }

        // Handle special moves
        switch (flag) {
            case Move.FLAG_CASTLING_K -> {
                castlingReaction(startSquare + 3, true);
                castlingAvailability[Piece.isWhite(movingPiece) ? 0 : 2] = true;
            }
            case Move.FLAG_CASTLING_Q -> {
                castlingReaction(startSquare - 4, true);
                castlingAvailability[Piece.isWhite(movingPiece) ? 1 : 3] = true;
            }
            case Move.FLAG_EN_PASSANT -> {
                int captureSquare = Piece.isWhite(movingPiece) ? targetSquare + 8 : targetSquare - 8;
                setBit(captureSquare, undoInfo.capturedEPPiece);
            }
            // FLAG_EP_TARGET, FLAG_NORMAL, FLAG_PROMO_*: no special bitboard work; state restored below.
        }
        
        // Restore game state
        activeColor = Piece.isWhite(activeColor) ? Piece.Black : Piece.White;
        epTargetSquare = undoInfo.previousEpTargetSquare;
        halfmoveClock = undoInfo.previousHalfmoveClock;
        fullMoves = undoInfo.previousFullMoves;
        System.arraycopy(undoInfo.previousCastlingRights, 0, castlingAvailability, 0, 4);
        
        // Update occupancy masks; invalidate lazy attacked-squares cache.
        recomputeOccupancies();
        attackedSquaresValid = false;

        // Restore the exact current-position hash from the ordinary move's undo record.
        // The preceding position may have been created by makeNullMove(), which deliberately
        // does not add a null position to repetition history or advance zobristSP.
        zobristHash = undoInfo.previousZobristHash;
        pawnZobristHash = undoInfo.previousPawnZobristHash;

        if (!searchMode) {
            movesPlayed.remove(movesPlayed.size() - 1);
            boardStates.remove(boardStates.size() - 1);
        }
        if (zobristSP > 0) {
            zobristSP--;
        }
    }
    
    private void castlingReaction(int rookSquare, boolean reverse) {
        if (rookSquare % 8 == 0) {
            // Queen-side castling:
            if (!reverse) {
                int rook = getPiece(rookSquare);
                clearBit(rookSquare, rook);
                setBit(rookSquare + 3, rook);
            } else {
                int rook = getPiece(rookSquare + 3);
                clearBit(rookSquare + 3, rook);
                setBit(rookSquare, rook);
            }
        } else {
            // King-side castling:
            if (!reverse) {
                int rook = getPiece(rookSquare);
                clearBit(rookSquare, rook);
                setBit(rookSquare - 2, rook);
            } else {
                int rook = getPiece(rookSquare - 2);
                clearBit(rookSquare - 2, rook);
                setBit(rookSquare, rook);
            }
        }
    }

    private void updateCastlingAvailabilityForMove(int movingPiece, int startSquare, int capturedPiece, int targetSquare) {
        if (Piece.type(movingPiece) == Piece.King) {
            if (Piece.isWhite(movingPiece)) {
                castlingAvailability[0] = false;
                castlingAvailability[1] = false;
            } else {
                castlingAvailability[2] = false;
                castlingAvailability[3] = false;
            }
        }

        if (Piece.type(movingPiece) == Piece.Rook) {
            if (Piece.isWhite(movingPiece)) {
                if (startSquare == 63) castlingAvailability[0] = false;
                if (startSquare == 56) castlingAvailability[1] = false;
            } else {
                if (startSquare == 7) castlingAvailability[2] = false;
                if (startSquare == 0) castlingAvailability[3] = false;
            }
        }

        if (capturedPiece != Piece.None && Piece.type(capturedPiece) == Piece.Rook) {
            if (Piece.isWhite(capturedPiece)) {
                if (targetSquare == 63) castlingAvailability[0] = false;
                if (targetSquare == 56) castlingAvailability[1] = false;
            } else {
                if (targetSquare == 7) castlingAvailability[2] = false;
                if (targetSquare == 0) castlingAvailability[3] = false;
            }
        }
    }

    public NullMoveState makeNullMove() {
        NullMoveState state = new NullMoveState(activeColor, epTargetSquare, halfmoveClock, fullMoves, zobristHash, repetitionFloor);
        repetitionFloor = zobristSP;

        // Side to move always toggles in Zobrist on a null move.
        zobristHash ^= ZobristHash.getKeyForBlackToMove();

        // Remove old EP file from hash if it was materially reachable.
        if (epTargetSquare >= 0 && isEnPassantCapturePossible(activeColor)) {
            zobristHash ^= ZobristHash.getKeyForEnPassantFile(epTargetSquare % 8);
        }

        epTargetSquare = -1;

        if (Piece.isWhite(activeColor)) {
            activeColor = Piece.Black;
        } else {
            activeColor = Piece.White;
            fullMoves++;
        }

        // Null move is neither a pawn move nor a capture.
        halfmoveClock++;

        return state;
    }

    public void unmakeNullMove(NullMoveState state) {
        activeColor = state.previousActiveColor();
        epTargetSquare = state.previousEpTargetSquare();
        halfmoveClock = state.previousHalfmoveClock();
        fullMoves = state.previousFullMoves();
        zobristHash = state.previousZobristHash();
        repetitionFloor = state.previousRepetitionFloor();
    }

    // Function for converting an index to a chess square notation (e5, d4, etc.):
    private String getChessSquare(int square) {
        if (square < 0 || square > 63) {
            throw new IllegalArgumentException("invalid square : index out of bounds");
        }

        int rank = 8 - (square / 8);
        char file = (char) (97 + (square % 8));

        return String.format("%s%d", file, rank);
    }

    public int getKingSquare(int color) {
        long bb = (color == Piece.White) ? whiteKing : blackKing;
        if (bb == 0L) throw new IllegalStateException("error: could not find king on board");
        return Long.numberOfTrailingZeros(bb);
    }

    public boolean isActiveColorInCheck() {
        int opponent = (activeColor == Piece.White) ? Piece.Black : Piece.White;
        return isSquareAttackedBy(getKingSquare(activeColor), opponent);
    }

    /** Returns true if the given color's king is attacked by any opponent piece. O(1) via bitboard lookups. */
    public boolean isColorKingInCheck(int color) {
        int opponent = (color == Piece.White) ? Piece.Black : Piece.White;
        return isSquareAttackedBy(getKingSquare(color), opponent);
    }

    /**
     * Whether the side to move's legal move leaves the other king in check, without making the move. Covers direct,
     * discovered, castling rook, promotion and en passant checks.
     */
    public boolean givesCheck(int packed) {
        int from = Move.from(packed);
        int to = Move.to(packed);
        int flag = Move.flag(packed);
        boolean white = activeColor == Piece.White;
        long fromBit = 1L << from;
        long toBit = 1L << to;
        long kingBit = white ? blackKing : whiteKing;
        int king = Long.numberOfTrailingZeros(kingBit);

        long queens = white ? whiteQueens : blackQueens;
        long straight = queens | (white ? whiteRooks : blackRooks);
        long diagonal = queens | (white ? whiteBishops : blackBishops);
        // What stands on the target square afterwards: the moved piece, or the promoted one.
        boolean promotion = Move.isPromotion(packed);
        boolean movesStraight = flag == Move.FLAG_PROMO_Q || flag == Move.FLAG_PROMO_R
                || (!promotion && (straight & fromBit) != 0);
        boolean movesDiagonal = flag == Move.FLAG_PROMO_Q || flag == Move.FLAG_PROMO_B
                || (!promotion && (diagonal & fromBit) != 0);
        boolean movesKnight = flag == Move.FLAG_PROMO_N || ((white ? whiteKnights : blackKnights) & fromBit) != 0;
        boolean movesPawn = !promotion && ((white ? whitePawns : blackPawns) & fromBit) != 0;

        if (movesKnight && (AttackTables.KNIGHT_ATTACKS[to] & kingBit) != 0) return true;
        if (movesPawn) {
            long attacks = white
                    ? ((toBit & ~FILE_A) >>> 9) | ((toBit & ~FILE_H) >>> 7)
                    : ((toBit & ~FILE_A) << 7) | ((toBit & ~FILE_H) << 9);
            if ((attacks & kingBit) != 0) return true;
        }

        long occ = (allOccupancy ^ fromBit) | toBit;
        straight &= ~fromBit;
        diagonal &= ~fromBit;
        if (movesStraight) straight |= toBit;
        if (movesDiagonal) diagonal |= toBit;
        if (flag == Move.FLAG_EN_PASSANT) {
            occ ^= 1L << (white ? to + 8 : to - 8);
        } else if (flag == Move.FLAG_CASTLING_K || flag == Move.FLAG_CASTLING_Q) {
            long rookFrom = 1L << (flag == Move.FLAG_CASTLING_K ? from + 3 : from - 4);
            long rookTo = 1L << (flag == Move.FLAG_CASTLING_K ? from + 1 : from - 1);
            occ = (occ ^ rookFrom) | rookTo;
            straight = (straight & ~rookFrom) | rookTo;
        }

        // Looking out from the king covers the moved piece's own check and anything its departure uncovers.
        return (straight != 0 && (MagicBitboards.getRookAttacks(king, occ) & straight) != 0)
                || (diagonal != 0 && (MagicBitboards.getBishopAttacks(king, occ) & diagonal) != 0);
    }

    /**
     * Returns true if square {@code sq} is attacked by any piece of {@code byColor}.
     * Uses magic bitboards for sliding pieces and precomputed tables for knights/kings.
     * O(1) — no move generation involved.
     */
    public boolean isSquareAttackedBy(int sq, int byColor) {
        long pawns = byColor == Piece.White ? whitePawns : blackPawns;
        return isSquareAttackedBy(sq, byColor, allOccupancy, pawns);
    }

    /** As above, with the occupancy and the attacking side's pawns given, for questions about a position not on the board. */
    public boolean isSquareAttackedBy(int sq, int byColor, long occ, long pawns) {
        if (byColor == Piece.White) {
            if ((MagicBitboards.getRookAttacks(sq, occ)   & (whiteRooks | whiteQueens))   != 0) return true;
            if ((MagicBitboards.getBishopAttacks(sq, occ) & (whiteBishops | whiteQueens)) != 0) return true;
            if ((AttackTables.KNIGHT_ATTACKS[sq]          & whiteKnights)                 != 0) return true;
            if ((AttackTables.KING_ATTACKS[sq]            & whiteKing)                    != 0) return true;
            // White pawns attack diagonally upward (toward smaller indices)
            long pawnAttacks = ((pawns & ~FILE_A) >>> 9) | ((pawns & ~FILE_H) >>> 7);
            return (pawnAttacks & (1L << sq)) != 0;
        } else {
            if ((MagicBitboards.getRookAttacks(sq, occ)   & (blackRooks | blackQueens))   != 0) return true;
            if ((MagicBitboards.getBishopAttacks(sq, occ) & (blackBishops | blackQueens)) != 0) return true;
            if ((AttackTables.KNIGHT_ATTACKS[sq]          & blackKnights)                 != 0) return true;
            if ((AttackTables.KING_ATTACKS[sq]            & blackKing)                    != 0) return true;
            // Black pawns attack diagonally downward (toward larger indices)
            long pawnAttacks = ((pawns & ~FILE_A) << 7) | ((pawns & ~FILE_H) << 9);
            return (pawnAttacks & (1L << sq)) != 0;
        }
    }

    public boolean isCheckmate() {
        MovesGenerator movesGenerator = new MovesGenerator(this);
        boolean inCheck = movesGenerator.isKingInCheck(getKingSquare(activeColor), activeColor)[0];
        boolean hasLegalMoves = !movesGenerator.getActiveMoves(activeColor).isEmpty();
        return inCheck && !hasLegalMoves;
    }

    public boolean isStalemate() {
        MovesGenerator movesGenerator = new MovesGenerator(this);
        boolean inCheck = movesGenerator.isKingInCheck(getKingSquare(activeColor), activeColor)[0];
        boolean hasLegalMoves = !movesGenerator.getActiveMoves(activeColor).isEmpty();
        return !inCheck && !hasLegalMoves;
    }

    public boolean isThreefoldRepetition() {
        int repetitions = 0;
        for (int i = 0; i < zobristSP; i++) {
            if (zobristStack[i] == zobristHash) {
                repetitions++;
            }
        }
        return repetitions >= 3;
    }

    /** A search cycle or a third occurrence across game history and the current line. */
    public boolean isRepetitionDraw() {
        int current = zobristSP - 1;
        if (current < repetitionFloor) return false; // A null move has no history entry.
        int first = Math.max(repetitionFloor, current - Math.max(0, halfmoveClock));
        int earlierMatches = 0;
        for (int i = current - 2; i >= first; i -= 2) {
            if (zobristStack[i] == zobristHash && (i >= searchRootIndex || ++earlierMatches == 2)) {
                return true;
            }
        }
        return false;
    }

    /** Returns total occurrences of current position in the reversible repetition window (>= 1). */
    public int reversibleOccurrenceCount() {
        int current = zobristSP - 1;
        if (current < repetitionFloor) return 0;
        int first = Math.max(repetitionFloor, current - Math.max(0, halfmoveClock));
        int count = 1;
        for (int i = current - 2; i >= first; i -= 2) {
            if (zobristStack[i] == zobristHash) {
                count++;
            }
        }
        return count;
    }

    /** Whether a position has occurred twice since the last irreversible move, the current position included. */
    public boolean hasRepeated() {
        int current = zobristSP - 1;
        int first = Math.max(repetitionFloor, current - Math.max(0, halfmoveClock));
        for (int i = current; i - 4 >= first; i--) {
            for (int j = i - 4; j >= first; j -= 2) {
                if (zobristStack[i] == zobristStack[j]) return true;
            }
        }
        return false;
    }

    public boolean isFiftyMoveRuleDraw() {
        return halfmoveClock >= 100;
    }

    public boolean isInsufficientMaterial() {
        if (whitePawns != 0 || whiteRooks != 0 || whiteQueens != 0) return false;
        if (blackPawns != 0 || blackRooks != 0 || blackQueens != 0) return false;
        int wMinors = Long.bitCount(whiteKnights) + Long.bitCount(whiteBishops);
        int bMinors = Long.bitCount(blackKnights) + Long.bitCount(blackBishops);
        if (wMinors == 0 && bMinors == 0) return true;
        if (wMinors == 1 && bMinors == 0) return true;
        if (wMinors == 0 && bMinors == 1) return true;
        if (wMinors == 1 && bMinors == 1 && whiteKnights == 0 && blackKnights == 0) {
            int wSq = Long.numberOfTrailingZeros(whiteBishops);
            int bSq = Long.numberOfTrailingZeros(blackBishops);
            return ((wSq / 8 + wSq % 8) % 2) == ((bSq / 8 + bSq % 8) % 2);
        }
        return false;
    }

    public String toFen() {
        return getCurrentFEN();
    }

    // Getters and setters:
    public int getPiece(int square) {
        if (square < 0 || square > 63) {
            throw new IllegalArgumentException("invalid square : index out of bounds");
        }

        return pieceOn[square];
    }

    public int[] getGrid() {
        return pieceOn.clone();
    }

    public int getActiveColor() {
        return activeColor;
    }

    public boolean[] getCastlingAvailability() {
        return castlingAvailability;
    }

    public int getEpTargetSquare() {
        return epTargetSquare;
    }

    public int getHalfmoveClock() {
        return halfmoveClock;
    }

    public int getFullMoves() {
        return fullMoves;
    }
    
    // Bitboard getters for snapshots and serialization
    public long getWhitePawns() { return whitePawns; }
    public long getWhiteKnights() { return whiteKnights; }
    public long getWhiteBishops() { return whiteBishops; }
    public long getWhiteRooks() { return whiteRooks; }
    public long getWhiteQueens() { return whiteQueens; }
    public long getWhiteKing() { return whiteKing; }
    public long getBlackPawns() { return blackPawns; }
    public long getBlackKnights() { return blackKnights; }
    public long getBlackBishops() { return blackBishops; }
    public long getBlackRooks() { return blackRooks; }
    public long getBlackQueens() { return blackQueens; }
    public long getBlackKing() { return blackKing; }
    public long getWhiteOccupancy() { return whiteOccupancy; }
    public long getBlackOccupancy() { return blackOccupancy; }
    public long getAllOccupancy() { return allOccupancy; }
    
    public long getZobristHash() {
        return zobristHash;
    }

    /** Returns the incrementally maintained MG material+PST score (white minus black). */
    public int getIncMgScore() { return incMgScore; }

    /** Returns the incrementally maintained EG material+PST score (white minus black). */
    public int getIncEgScore() { return incEgScore; }

    /**
     * Returns the Zobrist hash of the pawn structure only (white and black pawns by square), maintained
     * incrementally by makeMove/unmakeMove. Keys the pawn hash table in the evaluator. O(1).
     */
    public long getPawnZobristHash() {
        return pawnZobristHash;
    }

    /** The pawn-structure key if {@code piece} is a pawn, otherwise 0 (so it can be XORed unconditionally). */
    private static long pawnKey(int piece, int square) {
        return Piece.type(piece) == Piece.Pawn ? ZobristHash.getKeyForPieceSquare(piece, square) : 0L;
    }

    /**
     * Recomputes the pawn-structure hash from the pawn bitboards. O(pawns). Used to initialise the incremental
     * value and by tests as the reference the incremental value must equal.
     */
    public long recomputePawnZobristHash() {
        long hash = 0L;
        int whitePawnPiece = Piece.White | Piece.Pawn;
        long wp = whitePawns;
        while (wp != 0) {
            hash ^= ZobristHash.getKeyForPieceSquare(whitePawnPiece, Long.numberOfTrailingZeros(wp));
            wp &= wp - 1;
        }
        int blackPawnPiece = Piece.Black | Piece.Pawn;
        long bp = blackPawns;
        while (bp != 0) {
            hash ^= ZobristHash.getKeyForPieceSquare(blackPawnPiece, Long.numberOfTrailingZeros(bp));
            bp &= bp - 1;
        }
        return hash;
    }

    public BitboardPosition toBitboardPosition() {
        BitboardPosition position = new BitboardPosition();
        position.whitePawns = this.whitePawns;
        position.whiteKnights = this.whiteKnights;
        position.whiteBishops = this.whiteBishops;
        position.whiteRooks = this.whiteRooks;
        position.whiteQueens = this.whiteQueens;
        position.whiteKing = this.whiteKing;
        position.blackPawns = this.blackPawns;
        position.blackKnights = this.blackKnights;
        position.blackBishops = this.blackBishops;
        position.blackRooks = this.blackRooks;
        position.blackQueens = this.blackQueens;
        position.blackKing = this.blackKing;
        position.whiteOccupancy = this.whiteOccupancy;
        position.blackOccupancy = this.blackOccupancy;
        position.allOccupancy = this.allOccupancy;
        position.whiteToMove = Piece.isWhite(this.activeColor);
        position.castlingRights = toCastlingRights(this.castlingAvailability);
        position.enPassantSquare = this.epTargetSquare;
        position.halfmoveClock = this.halfmoveClock;
        position.fullmoveNumber = this.fullMoves;
        return position;
    }
    
    private int toCastlingRights(boolean[] castlingAvailability) {
        int rights = 0;
        if (castlingAvailability[0]) rights |= 0x1; // White kingside
        if (castlingAvailability[1]) rights |= 0x2; // White queenside
        if (castlingAvailability[2]) rights |= 0x4; // Black kingside
        if (castlingAvailability[3]) rights |= 0x8; // Black queenside
        return rights;
    }
}
