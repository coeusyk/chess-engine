package coeusyk.game.chess.core.syzygy;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.util.ArrayList;
import java.util.List;

/**
 * Probes local Syzygy files for one search thread, over tables that all threads share. Not thread safe.
 *
 * <p>The root ranking is translated from root_probe_dtz and root_probe_wdl of Fathom's src/tbprobe.c (MIT, see
 * licenses/Fathom-MIT.txt). It adds one rule of Stockfish's root_probe, that a move which repeats a position for the third
 * time is a draw, and one of its own: a winning move that lets the opponent do so with the next move ranks just above the
 * draws.
 */
public final class LocalSyzygyProber implements SyzygyProber {

    private static final int WIN_THE_OPPONENT_CAN_REPEAT = 1;

    private final SyzygyTables tables;
    private final SyzygyProbe probe;
    private final boolean respect50MoveRule;
    private final int[] replies = new int[256];

    public LocalSyzygyProber(SyzygyTables tables, boolean respect50MoveRule) {
        this.tables = tables;
        this.probe = new SyzygyProbe(tables);
        this.respect50MoveRule = respect50MoveRule;
    }

    /**
     * The value of the position with a halfmove clock of 0, so the caller asks only when the clock is there. With the
     * fifty-move rule a cursed win and a blessed loss are draws, without it a win and a loss.
     */
    @Override
    public WDLResult probeWDL(Board board) {
        int wdl = probe.wdl(board);
        if (wdl == SyzygyProbe.FAILED) return WDLResult.INVALID;
        if (wdl == 0 || (respect50MoveRule && Math.abs(wdl) == 1)) return WDLResult.draw();
        return wdl > 0 ? WDLResult.win() : WDLResult.loss();
    }

    /** No single table move: the root moves are ranked instead. */
    @Override
    public DTZResult probeDTZ(Board board) {
        return DTZResult.INVALID;
    }

    @Override
    public boolean isAvailable() {
        return tables.maxPieces() > 0;
    }

    @Override
    public int getPieceLimit() {
        return tables.maxPieces();
    }

    /** The tables are used at the root only. Probing inside the search is a separate decision (#524). */
    @Override
    public boolean allowsInteriorProbing() {
        return false;
    }

    /**
     * With the DTZ tables: all the moves that still win within the fifty-move rule rank alike, until a position has
     * repeated, after which only the fastest of them are left. A loss is resisted the longest where the rule can still
     * save it. Without them the WDL tables keep the outcome but make no progress towards it.
     */
    @Override
    public boolean rankRootMoves(Board board, List<Move> moves) {
        boolean[] castling = board.getCastlingAvailability();
        if (castling[0] || castling[1] || castling[2] || castling[3]) return false;
        int[] ranks = new int[moves.size()];
        if (!rankByDtz(board, moves, ranks) && !rankByWdl(board, moves, ranks)) return false;

        int best = Integer.MIN_VALUE;
        for (int rank : ranks) best = Math.max(best, rank);
        int kept = 0;
        for (int i = 0; i < ranks.length; i++) {
            if (ranks[i] == best) moves.set(kept++, moves.get(i));
        }
        moves.subList(kept, moves.size()).clear();
        return true;
    }

    private boolean rankByDtz(Board board, List<Move> moves, int[] ranks) {
        int clock = board.getHalfmoveClock();
        boolean repeated = board.hasRepeated();
        for (int i = 0; i < ranks.length; i++) {
            board.makeMove(moves.get(i));
            int plies = plies(board);
            boolean drawn = repeated && plies > 0 && opponentCanRepeat(board);
            board.unmakeMove();
            if (plies == SyzygyProbe.FAILED) return false;
            // A rank of 1000 is a sure win and -1000 a sure loss; the fifty-move rule moves the others towards 0.
            if (drawn) {
                ranks[i] = WIN_THE_OPPONENT_CAN_REPEAT;
            } else if (plies > 0) {
                ranks[i] = plies + clock <= 99 && !repeated ? 1000 : 1000 - (plies + clock);
            } else if (plies < 0) {
                ranks[i] = -plies * 2 + clock < 100 ? -1000 : -1000 + (-plies + clock);
            } else {
                ranks[i] = 0;
            }
        }
        return true;
    }

    /** The DTZ of the move that led here, counted for the side that made it, or {@link SyzygyProbe#FAILED}. */
    private int plies(Board board) {
        if (board.reversibleOccurrenceCount() >= 3) return 0;
        int plies;
        if (board.getHalfmoveClock() == 0) {
            int wdl = probe.wdl(board);
            if (wdl == SyzygyProbe.FAILED) return wdl;
            plies = wdl == 0 ? 0 : wdl == -2 ? 1 : wdl == 2 ? -1 : wdl < 0 ? 101 : -101;
        } else {
            int dtz = probe.dtz(board);
            if (dtz == SyzygyProbe.FAILED) return dtz;
            plies = dtz == 0 ? 0 : dtz < 0 ? 1 - dtz : -dtz - 1;
        }
        // A mating move counts as 1.
        if (plies == 2 && board.isActiveColorInCheck() && !MovesGenerator.hasLegalMove(board, replies)) return 1;
        return plies;
    }

    /**
     * True when a move of the side to move completes a third occurrence. The tables know no history, so the fastest win
     * can lead back into a position of a shuffle that the opponent only has to finish.
     */
    private static boolean opponentCanRepeat(Board board) {
        ArrayList<Move> answers = new ArrayList<>();
        new MovesGenerator(board, answers);
        for (Move answer : answers) {
            board.makeMove(answer);
            boolean third = board.reversibleOccurrenceCount() >= 3;
            board.unmakeMove();
            if (third) return true;
        }
        return false;
    }

    private boolean rankByWdl(Board board, List<Move> moves, int[] ranks) {
        boolean repeated = board.hasRepeated();
        for (int i = 0; i < ranks.length; i++) {
            board.makeMove(moves.get(i));
            int wdl = board.reversibleOccurrenceCount() >= 3 ? 0 : probe.wdl(board);
            boolean drawn = repeated && wdl < 0 && wdl != SyzygyProbe.FAILED && opponentCanRepeat(board);
            board.unmakeMove();
            if (wdl == SyzygyProbe.FAILED) return false;
            if (drawn) {
                ranks[i] = WIN_THE_OPPONENT_CAN_REPEAT;
                continue;
            }
            int value = respect50MoveRule ? -wdl : -2 * Integer.signum(wdl);
            ranks[i] = value == 2 ? 1000 : value == 1 ? 899 : value == 0 ? 0 : value == -1 ? -899 : -1000;
        }
        return true;
    }
}
