package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.models.Board;

import java.util.List;

/** Small labelled datasets shared by the optimiser tests. */
final class TunerTestPositions {

    private TunerTestPositions() {
    }

    static List<LabelledPosition> perfectlyDrawnPositions() {
        Board startpos = new Board();
        return List.of(
                new LabelledPosition(TunerPosition.from(startpos), 0.5),
                new LabelledPosition(TunerPosition.from(startpos), 0.5),
                new LabelledPosition(TunerPosition.from(startpos), 0.5)
        );
    }

    // Mixed dataset with some prediction error so the optimiser has something to improve.
    static List<LabelledPosition> mixedOutcomePositions() {
        Board startpos = new Board();
        Board whiteUp = new Board("rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
        Board blackUp = new Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR b KQkq - 0 1");
        return List.of(
                new LabelledPosition(TunerPosition.from(whiteUp),  1.0),   // White up a queen → White wins
                new LabelledPosition(TunerPosition.from(blackUp),  0.0),   // Black up a queen → Black wins
                new LabelledPosition(TunerPosition.from(startpos), 0.5),   // Equal → draw
                new LabelledPosition(TunerPosition.from(startpos), 0.5)
        );
    }
}
