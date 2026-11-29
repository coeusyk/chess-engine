package coeusyk.game.chess.core.notation;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.models.Piece;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.util.ArrayList;
import java.util.List;

public class SanConverter {

    public static String toSan(Move move, Board board) {
        if (move == null || board == null) {
            return null;
        }

        int movingPiece = board.getPiece(move.startSquare);
        int pieceType = Piece.type(movingPiece);

        StringBuilder san = new StringBuilder();

        if ("castle-k".equals(move.reaction)) {
            san.append("O-O");
        } else if ("castle-q".equals(move.reaction)) {
            san.append("O-O-O");
        } else {
            boolean isCapture = isCapture(board, move);
            String targetSquare = squareToAlgebraic(move.targetSquare);

            if (pieceType == Piece.Pawn) {
                if (isCapture) {
                    san.append(fileChar(move.startSquare));
                    san.append('x');
                }
                san.append(targetSquare);
                appendPromotionSuffix(san, move.reaction);
            } else {
                san.append(pieceLetter(pieceType));
                san.append(buildDisambiguation(move, board, pieceType));
                if (isCapture) {
                    san.append('x');
                }
                san.append(targetSquare);
            }
        }

        appendCheckOrMateSuffix(san, board, move);
        return san.toString();
    }

    public static Move fromSan(String san, Board board) {
        if (san == null || board == null) {
            return null;
        }

        String normalizedInput = normalizeSan(san);
        if (normalizedInput.isEmpty()) {
            return null;
        }

        ArrayList<Move> legalMoves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());
        for (Move move : legalMoves) {
            String candidate = normalizeSan(toSan(move, board));
            if (normalizedInput.equals(candidate)) {
                return move;
            }
        }

        return null;
    }

    private static boolean isCapture(Board board, Move move) {
        return "en-passant".equals(move.reaction) || board.getPiece(move.targetSquare) != Piece.None;
    }

    private static String buildDisambiguation(Move move, Board board, int pieceType) {
        List<Move> candidates = new ArrayList<>();
        ArrayList<Move> legalMoves = new MovesGenerator(board).getActiveMoves(board.getActiveColor());

        for (Move legalMove : legalMoves) {
            if (legalMove.startSquare == move.startSquare && legalMove.targetSquare == move.targetSquare) {
                continue;
            }

            if (legalMove.targetSquare != move.targetSquare) {
                continue;
            }

            int candidatePiece = board.getPiece(legalMove.startSquare);
            if (Piece.type(candidatePiece) == pieceType) {
                candidates.add(legalMove);
            }
        }

        if (candidates.isEmpty()) {
            return "";
        }

        int moveFile = move.startSquare % 8;
        int moveRank = move.startSquare / 8;

        boolean sameFileExists = false;
        boolean sameRankExists = false;

        for (Move candidate : candidates) {
            int file = candidate.startSquare % 8;
            int rank = candidate.startSquare / 8;

            if (file == moveFile) {
                sameFileExists = true;
            }
            if (rank == moveRank) {
                sameRankExists = true;
            }
        }

        if (!sameFileExists) {
            return String.valueOf(fileChar(move.startSquare));
        }

        if (!sameRankExists) {
            return String.valueOf(rankChar(move.startSquare));
        }

        return "" + fileChar(move.startSquare) + rankChar(move.startSquare);
    }

    private static void appendPromotionSuffix(StringBuilder san, String reaction) {
        if (reaction == null) {
            return;
        }

        switch (reaction) {
            case "promote-q" -> san.append("=Q");
            case "promote-r" -> san.append("=R");
            case "promote-b" -> san.append("=B");
            case "promote-n" -> san.append("=N");
            default -> {
            }
        }
    }

    private static void appendCheckOrMateSuffix(StringBuilder san, Board board, Move move) {
        Board copy = new Board(board.toFen());
        copy.makeMove(move);
        if (copy.isCheckmate()) {
            san.append('#');
        } else if (copy.isActiveColorInCheck()) {
            san.append('+');
        }
    }

    private static char pieceLetter(int pieceType) {
        return switch (pieceType) {
            case Piece.Knight -> 'N';
            case Piece.Bishop -> 'B';
            case Piece.Rook -> 'R';
            case Piece.Queen -> 'Q';
            case Piece.King -> 'K';
            default -> '\0';
        };
    }

    public static String toUci(Move move) {
        if (move == null) {
            throw new IllegalArgumentException("move must not be null");
        }
        String suffix = "";
        if (move.reaction != null) {
            suffix = switch (move.reaction) {
                case "promote-q" -> "q";
                case "promote-r" -> "r";
                case "promote-b" -> "b";
                case "promote-n" -> "n";
                default -> "";
            };
        }
        return squareToAlgebraic(move.startSquare) + squareToAlgebraic(move.targetSquare) + suffix;
    }

    public static String squareToAlgebraic(int square) {
        return "" + fileChar(square) + rankChar(square);
    }

    private static char fileChar(int square) {
        return (char) ('a' + (square % 8));
    }

    private static char rankChar(int square) {
        return (char) ('8' - (square / 8));
    }

    private static String normalizeSan(String san) {
        String normalized = san.trim();
        if (normalized.isEmpty()) {
            return "";
        }

        normalized = normalized
                .replace("0-0-0", "O-O-O")
                .replace("0-0", "O-O")
                .replace("e.p.", "")
                .replace("ep", "")
                .replace("+", "")
                .replace("#", "")
                .replace("!", "")
                .replace("?", "")
                .replace(";", "")
                .trim();

        if (normalized.endsWith("+") || normalized.endsWith("#")) {
            normalized = normalized.substring(0, normalized.length() - 1);
        }

        // Case must be preserved, not folded: toSan() encodes real chess semantics in
        // case (piece letters N/B/R/Q/K are always uppercase; a pawn move/capture has no
        // piece letter and starts with a lowercase file letter). Folding to uppercase
        // made e.g. "bxc5" (b-pawn captures c5) and "Bxc5" (bishop captures c5) collapse
        // to the identical string "BXC5", so fromSan() could silently match the wrong
        // piece whenever both a pawn and a bishop/rook/etc. could legally reach the same
        // destination square via a capture -- discovered replaying real SPRT PGNs for
        // issue #181, where this caused a black pawn capture to be mis-matched to a
        // bishop capture, corrupting the replayed position from that point on.
        return normalized;
    }
}