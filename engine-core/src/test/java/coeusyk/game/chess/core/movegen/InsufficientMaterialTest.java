package coeusyk.game.chess.core.movegen;

import coeusyk.game.chess.core.models.Board;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

class InsufficientMaterialTest {

    @ParameterizedTest
    @ValueSource(strings = {
            "4k3/8/8/8/8/8/8/4K3 w - - 0 1",        // bare kings
            "4k3/8/8/8/8/8/8/1N2K3 w - - 0 1",      // one knight
            "4k3/8/8/8/8/8/8/2B1K3 w - - 0 1",      // one bishop
            "4kb2/8/8/8/8/8/8/2B1K3 w - - 0 1",     // a bishop each, on one colour
            "4k3/8/8/8/8/4B3/8/2B1K3 w - - 0 1",    // two white bishops on one colour
            "2b1k3/8/4b3/8/8/8/8/4K3 w - - 0 1",    // two black bishops on one colour
            "4kb2/8/8/8/8/4B3/8/2B1K3 w - - 0 1",   // bishops of both sides, all on one colour
            "4k3/8/8/8/8/4B3/3B4/2B1K3 w - - 0 1",  // three bishops on one colour
    })
    void deadByMaterial(String fen) {
        assertTrue(new Board(fen).isInsufficientMaterial(), fen);
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "4k3/8/8/8/8/8/8/2B1KB2 w - - 0 1",     // two bishops on both colours
            "2b1k3/8/8/8/8/8/8/2B1K3 w - - 0 1",    // a bishop each, on both colours
            "4kb2/8/8/8/8/3B4/8/2B1K3 w - - 0 1",   // one of three bishops on the other colour
            "4k3/8/8/8/8/8/8/1NN1K3 w - - 0 1",     // two knights
            "1n2k3/8/8/8/8/8/8/1N2K3 w - - 0 1",    // a knight each
            "4k3/8/8/8/8/8/8/1NB1K3 w - - 0 1",     // knight and bishop
            "4kb2/8/8/8/8/8/8/1N2K3 w - - 0 1",     // knight against bishop
            "4k3/8/8/8/8/8/4P3/2B1K3 w - - 0 1",    // a pawn
            "4k3/8/8/8/8/8/8/R3K3 w - - 0 1",       // a rook
            "3qk3/8/8/8/8/8/8/4K3 w - - 0 1",       // a queen
    })
    void matingMaterialRemains(String fen) {
        assertFalse(new Board(fen).isInsufficientMaterial(), fen);
    }
}
