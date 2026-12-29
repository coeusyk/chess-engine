package coeusyk.game.chess.core.syzygy;

/**
 * Result of a Syzygy WDL (Win/Draw/Loss) tablebase probe.
 */
public record WDLResult(WDL wdl, boolean valid) {

    public enum WDL {
        WIN, DRAW, LOSS
    }

    public static final WDLResult INVALID = new WDLResult(null, false);
    private static final WDLResult WON = new WDLResult(WDL.WIN, true);
    private static final WDLResult DRAWN = new WDLResult(WDL.DRAW, true);
    private static final WDLResult LOST = new WDLResult(WDL.LOSS, true);

    public static WDLResult win() {
        return WON;
    }

    public static WDLResult draw() {
        return DRAWN;
    }

    public static WDLResult loss() {
        return LOST;
    }
}
