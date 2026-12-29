package coeusyk.game.chess.core.search;

/** Stockfish 19's own network evaluation, from sf19/sfeval.cpp. */
final class LabSfNet {
    private LabSfNet() {
    }

    static native int init(String netPathOrEmpty);

    /** White P N B R Q K, then black, a1 = bit 0. Side to move's view, Stockfish units, optimism 0. */
    static native int eval(long[] pieces, int whiteToMove, int rule50);
}
