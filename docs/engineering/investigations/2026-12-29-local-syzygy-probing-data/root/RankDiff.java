import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import coeusyk.game.chess.core.syzygy.LocalSyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyProber;
import coeusyk.game.chess.core.syzygy.SyzygyTables;

import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

/**
 * Compares the kept root moves of LocalSyzygyProber with the output of rank.c.
 * Usage: RankDiff TABLES WDL_ONLY_TABLES REFERENCE_FILE
 * The "repeated" column is checked on the same position and clock reached through a king cycle, so that the board's
 * history has repeated; positions where that cannot be built are counted and skipped.
 */
public class RankDiff {

    static String uci(Move m) {
        String promo = m.reaction != null && m.reaction.startsWith("promote-") ? m.reaction.substring(8) : "";
        return "" + (char) ('a' + m.startSquare % 8) + (8 - m.startSquare / 8)
                + (char) ('a' + m.targetSquare % 8) + (8 - m.targetSquare / 8) + promo;
    }

    static List<Move> legal(Board board) {
        ArrayList<Move> moves = new ArrayList<>();
        new MovesGenerator(board, moves);
        return moves;
    }

    static String kept(LocalSyzygyProber prober, Board board, int[] settled) {
        List<Move> moves = legal(board);
        String before = board.toFen();
        SyzygyProber.RootRanking ranking = prober.rankRootMoves(board, moves);
        if (!board.toFen().equals(before)) throw new IllegalStateException("board changed " + before);
        if (ranking == SyzygyProber.RootRanking.NONE) return "x";
        settled[ranking == SyzygyProber.RootRanking.SETTLED ? 0 : 1]++;
        return moves.stream().map(RankDiff::uci).sorted().collect(Collectors.joining(" "));
    }

    /** A quiet king move and its way back, for the side to move; null when there is none. */
    static Move[] cycleMoves(Board board) {
        for (Move m : legal(board)) {
            if (board.getPiece(m.targetSquare) != 0 || (board.getPiece(m.startSquare) & 7) != 6 || m.reaction != null) {
                continue;
            }
            return new Move[] {m, new Move(m.targetSquare, m.startSquare)};
        }
        return null;
    }

    static boolean play(Board board, Move wanted) {
        for (Move m : legal(board)) {
            if (m.startSquare == wanted.startSquare && m.targetSquare == wanted.targetSquare && m.reaction == null) {
                board.makeMove(m);
                return true;
            }
        }
        return false;
    }

    /** The position of the FEN, reached so that it is a second occurrence and has the same halfmove clock. */
    static Board repeatedBoard(String fen) {
        String[] f = fen.split(" ");
        int clock = Integer.parseInt(f[4]);
        if (clock < 4 || !f[3].equals("-")) return null;
        Board board = new Board(f[0] + " " + f[1] + " " + f[2] + " - " + (clock - 4) + " " + f[5]);
        Move[] ours = cycleMoves(board);
        if (ours == null) return null;
        if (!play(board, ours[0])) return null;
        Move[] theirs = cycleMoves(board);
        if (theirs == null) return null;
        if (!play(board, theirs[0]) || !play(board, ours[1]) || !play(board, theirs[1])) return null;
        if (board.getHalfmoveClock() != clock || !board.hasRepeated()) return null;
        if (!board.toFen().split(" ")[0].equals(f[0])) return null;
        return board;
    }

    public static void main(String[] args) throws Exception {
        SyzygyTables full = SyzygyTables.open(args[0]);
        SyzygyTables wdlOnly = SyzygyTables.open(args[1]);
        LocalSyzygyProber on = new LocalSyzygyProber(full, true);
        LocalSyzygyProber wdlOn = new LocalSyzygyProber(wdlOnly, true);
        LocalSyzygyProber wdlOff = new LocalSyzygyProber(wdlOnly, false);
        long[] compared = new long[4];
        long[] wrong = new long[4];
        long[] skipped = new long[4];
        long positions = 0;
        long narrowed = 0;
        long fiftyMove = 0;
        int[] settled = new int[2];
        try (BufferedReader in = Files.newBufferedReader(Path.of(args[2]))) {
            String line;
            while ((line = in.readLine()) != null) {
                String[] field = line.split("\\|", -1);
                String fen = field[0];
                positions++;
                Board board = new Board(fen);
                int legalCount = legal(board).size();
                String[] mine = new String[4];
                mine[0] = kept(on, new Board(fen), settled);
                Board repeated = repeatedBoard(fen);
                mine[1] = repeated == null ? null : kept(on, repeated, settled);
                mine[2] = kept(wdlOn, new Board(fen), settled);
                mine[3] = kept(wdlOff, new Board(fen), settled);
                if (!mine[0].equals("x") && mine[0].split(" ").length < legalCount) narrowed++;
                if (!field[1].equals(field[4])) fiftyMove++;
                for (int column = 0; column < 4; column++) {
                    if (mine[column] == null) {
                        skipped[column]++;
                        continue;
                    }
                    compared[column]++;
                    if (!mine[column].equals(field[column + 1])) {
                        wrong[column]++;
                        if (wrong[column] <= 5) {
                            System.out.println("MISMATCH column " + column + " " + fen + " java=" + mine[column]
                                    + " fathom=" + field[column + 1]);
                        }
                    }
                }
            }
        }
        String[] names = {"dtz, no repetition", "dtz, repeated", "wdl, rule 50 on", "wdl, rule 50 off"};
        System.out.println("positions " + positions + ", dtz ranking kept fewer than all legal moves in " + narrowed
                + ", dtz and wdl sets differ in " + fiftyMove + ", settled/ranked " + settled[0] + "/" + settled[1]);
        for (int column = 0; column < 4; column++) {
            System.out.println(names[column] + ": compared " + compared[column] + ", mismatches " + wrong[column]
                    + ", skipped " + skipped[column]);
        }
    }
}
