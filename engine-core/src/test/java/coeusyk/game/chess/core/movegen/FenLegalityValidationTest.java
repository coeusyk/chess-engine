package coeusyk.game.chess.core.movegen;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.InvalidFenException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FenLegalityValidationTest {

    @Test
    void rejectsUnknownPieceAsAnInvalidFen() {
        String fen = "4k3/8/8/8/8/8/4x3/4K3 w - - 0 1";
        var error = assertThrows(InvalidFenException.class, () -> new Board(fen));
        assertEquals("Invalid FEN piece character 'x'", error.getMessage());
        assertFalse(Board.isLegalFen(fen));
    }

    @Test
    void acceptsLegalStartPositionFen() {
        assertTrue(Board.isLegalFen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"));
    }

    @Test
    void rejectsFenWhereSideNotToMoveIsInCheck() {
        assertFalse(Board.isLegalFen("1Q6/5pk1/2p3p1/1p2N2p/1b5P/1bn5/2r3P1/2K5 b - - 0 44"));
    }

    @Test
    void rejectsFenWithAdjacentKings() {
        assertFalse(Board.isLegalFen("8/8/8/8/8/8/4k3/4K3 w - - 0 1"));
    }

    @Test
    void rejectsFenWithPawnOnBackRank() {
        assertFalse(Board.isLegalFen("4k3/8/8/8/8/8/8/P3K3 w - - 0 1"));
    }

    @Test
    void rejectsFenWithAnEnPassantSquareOffItsRank() {
        assertFalse(Board.isLegalFen("8/pP6/8/8/8/8/k7/4K3 w - a8 0 1"));
        assertFalse(Board.isLegalFen("4k3/K7/8/8/8/8/Pp6/8 b - a1 0 1"));
    }

    @Test
    void rejectsFenWithAnOccupiedEnPassantSquare() {
        assertFalse(Board.isLegalFen("k7/8/3K4/3pP3/8/8/8/8 w - d6 0 1"));
    }

    @Test
    void acceptsFenWithAnEnPassantSquare() {
        assertTrue(Board.isLegalFen("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1"));
        assertTrue(Board.isLegalFen("4k3/8/8/8/3Pp3/8/8/4K3 b - d3 0 1"));
        // No pawn to capture: no en passant move is generated, so the position is still searchable.
        assertTrue(Board.isLegalFen("4k3/8/8/3P4/8/8/8/4K3 w - e6 0 1"));
    }
}
