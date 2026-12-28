import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/**
 * Exhaustive bounded mate search for tools/mate_moves.py. Depth-first proof-number search (df-pn) with no pruning: every
 * legal move of both sides is tried, so "proved" and "refuted" are both exact for the bound, given the move generator.
 * A bound counts the moves of the mating side.
 *
 * <p><b>Draw rules.</b> A forced mate has to hold against a defender who claims every draw available. A checkmate counts
 * before anything else, also when the move that gives it brings the halfmove clock to 100. Any other position is drawn
 * when its halfmove clock is 100 or more (a claim made by announcing that move comes to the same), or when it occurs for
 * the third time, counting the game given by the FEN and the moves. Positions repeat by placement, side to move, castling
 * rights and a legal en passant capture, which is what the Zobrist key holds. Stalemate is no mate. A dead position needs
 * no rule: no checkmate can follow from it.
 *
 * <p><b>Why only the game history is counted, not the positions of the line searched.</b> Draws only take proofs away, so
 * a refutation found while ignoring some of them holds under all of them. A proof found that way still holds, because the
 * mating side can always play a shortest mate, and a line of shortest mates never comes back to a position it has passed:
 * the later visit would have fewer moves left and a clock no lower, so the earlier one was not shortest. The one move a
 * query fixes may not be shortest, so a line can return once to the queried position, which is its second occurrence at
 * most unless the game already held it twice, and then the history draws it. So whether a node is drawn depends on its
 * position and clock alone, never on the path to it, and a table entry holds for every path.
 *
 * <p><b>The table</b> is cleared for each query, because the history belongs to the query. Its key is the position, the
 * half moves left and, only when the fifty-move rule can reach into them (clock + half moves left >= 100), the clock. An
 * entry without the clock is read only by nodes from which the rule is just as far out of reach.
 *
 * <pre>java -cp REFERENCE.jar tools/MateProver.java BUDGET &lt; queries &gt; verdicts</pre>
 *
 * The classpath must be a reference build, never the build under test. BUDGET is the number of moves made per query.
 * A query is one tab separated line: kind, FEN, moves played from the FEN (space separated, may be empty), move, bound.
 * <ul>
 * <li>{@code move}: does this move force mate within the bound, itself counted?</li>
 * <li>{@code any}: can the side to move force mate within the bound? The move is {@code -}.</li>
 * <li>{@code mated}: is the side to move mated within the bound whatever it plays? The move is {@code -}.</li>
 * </ul>
 * The answer lines come in the order of the queries: the smallest bound proved (0 if none), the largest bound refuted,
 * the moves made, and a proof tree or {@code -}. The query is unresolved if the budget ran out, which shows as nothing
 * proved and a refuted bound below the one asked.
 *
 * <p>The proof tree is JSON. With the defending side to move it is an object with one entry per legal reply, so an empty
 * object stands for checkmate. With the mating side to move it is {@code [move, tree]}. mate_moves.py checks it with
 * python-chess, which applies the draw rules itself and replays the game.
 */
public final class MateProver {

    public static void main(String[] args) throws Exception {
        long budget = Long.parseLong(args[0]);
        List<String> queries = new ArrayList<>();
        try (BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
            for (String line = in.readLine(); line != null; line = in.readLine()) {
                queries.add(line);
            }
        }
        // One solver and one table per thread, cleared for each query, so a verdict does not depend on the other queries.
        ThreadLocal<Solver> solvers = ThreadLocal.withInitial(Solver::new);
        ExecutorService pool = Executors.newFixedThreadPool(Math.min(4, Runtime.getRuntime().availableProcessors()));
        try {
            List<Future<String>> answers = new ArrayList<>();
            for (String query : queries) {
                answers.add(pool.submit(() -> solvers.get().answer(query.split("\t", -1), budget)));
            }
            for (Future<String> answer : answers) {
                System.out.println(answer.get());
                System.out.flush();
            }
        } finally {
            pool.shutdownNow();
        }
    }

    private static final class Solver {
        private static final int INFINITE = 1 << 28;
        private static final int TABLE_BITS = 20;
        private static final int PROBES = 8;
        private static final int MAX_PLY = 128;

        private final long[] keys = new long[1 << TABLE_BITS];
        private final int[] proofNumbers = new int[1 << TABLE_BITS];
        private final int[] disproofNumbers = new int[1 << TABLE_BITS];
        private final int[][] moveStack = new int[MAX_PLY][256];
        /** Occurrences of each position in the game up to and including the queried one. */
        private final Map<Long, Integer> history = new HashMap<>();
        private long makes;
        private long limit;

        String answer(String[] query, long budget) {
            String kind = query[0];
            Board board = new Board(query[1]);
            board.setSearchMode(true);
            history.clear();
            history.merge(board.getZobristHash(), 1, Integer::sum);
            for (String played : query[2].isEmpty() ? new String[0] : query[2].split(" ")) {
                board.makeMove(find(board, played));
                history.merge(board.getZobristHash(), 1, Integer::sum);
            }
            int bound = Integer.parseInt(query[4]);
            if (bound < 1 || 2 * bound >= MAX_PLY) {
                throw new IllegalArgumentException("bound out of range: " + bound);
            }
            Arrays.fill(keys, 0);
            makes = 0;
            limit = budget;
            int rootPly = 0;
            if (kind.equals("move")) {
                // A position that is already drawn when the move is to be chosen holds no mate.
                if (drawn(board, 0)) {
                    return "0\t" + bound + "\t0\t-";
                }
                board.makeMove(find(board, query[3]));
                rootPly = 1;
            }
            boolean attacker = kind.equals("any");
            int proved = 0;
            int refuted = 0;
            // Iterative deepening gives the shortest mate, so one query answers every bound up to the one asked.
            for (int n = 1; n <= bound; n++) {
                int plies = kind.equals("move") ? 2 * n - 2 : attacker ? 2 * n - 1 : 2 * n;
                search(board, attacker, plies, rootPly, INFINITE, INFINITE);
                int slot = slot(key(board, plies));
                if (slot >= 0 && proofNumbers[slot] == 0) {
                    proved = n;
                    String tree = attacker ? attackerTree(board, plies, rootPly) : defenderTree(board, plies, rootPly);
                    return proved + "\t" + refuted + "\t" + makes + "\t" + tree;
                }
                if (slot < 0 || disproofNumbers[slot] != 0) {
                    break;
                }
                refuted = n;
            }
            return proved + "\t" + refuted + "\t" + makes + "\t-";
        }

        /**
         * Df-pn below one node, within the thresholds. {@code plies} is the number of half moves left. The result is the
         * node's proof and disproof numbers in the table: proof number 0 is a forced mate, disproof number 0 is none.
         */
        private void search(Board board, boolean attacker, int plies, int ply, int proofLimit, int disproofLimit) {
            long me = key(board, plies);
            int[] moves = moveStack[ply];
            int count = MovesGenerator.generate(board, moves);
            if (count == 0) {
                boolean mated = !attacker && board.isActiveColorInCheck();
                store(me, mated ? 0 : INFINITE, mated ? INFINITE : 0);
                return;
            }
            if (drawn(board, ply) || plies <= 0) {
                store(me, INFINITE, 0);
                return;
            }
            long[] childKeys = new long[count];
            int[] childProof = new int[count];
            int[] childDisproof = new int[count];
            for (int i = 0; i < count; i++) {
                board.makeMove(moves[i]);
                makes++;
                childKeys[i] = key(board, plies - 1);
                int slot = slot(childKeys[i]);
                if (slot >= 0) {
                    childProof[i] = proofNumbers[slot];
                    childDisproof[i] = disproofNumbers[slot];
                } else if (attacker) {
                    boolean check = board.isActiveColorInCheck();
                    int replies = check || plies > 1 ? MovesGenerator.generate(board, moveStack[ply + 1]) : -1;
                    if (replies == 0 && check) {
                        childProof[i] = 0;
                        childDisproof[i] = INFINITE;
                    } else if (replies == 0 || plies == 1) {
                        childProof[i] = INFINITE;
                        childDisproof[i] = 0;
                    } else {
                        childProof[i] = replies + (check ? 0 : 2);
                        childDisproof[i] = 1;
                    }
                } else {
                    childProof[i] = 1;
                    childDisproof[i] = 1;
                }
                board.unmakeMove();
                if (attacker && childProof[i] == 0) {
                    store(childKeys[i], 0, INFINITE);
                    store(me, 0, INFINITE);
                    return;
                }
            }
            while (true) {
                long sum = 0;
                int best = INFINITE;
                int second = INFINITE;
                int bestIndex = -1;
                for (int i = 0; i < count; i++) {
                    int slot = slot(childKeys[i]);
                    if (slot >= 0) {
                        childProof[i] = proofNumbers[slot];
                        childDisproof[i] = disproofNumbers[slot];
                    }
                    int own = attacker ? childProof[i] : childDisproof[i];
                    sum += attacker ? childDisproof[i] : childProof[i];
                    if (own < best) {
                        second = best;
                        best = own;
                        bestIndex = i;
                    } else if (own < second) {
                        second = own;
                    }
                }
                int total = (int) Math.min(INFINITE, sum);
                int proof = attacker ? best : total;
                int disproof = attacker ? total : best;
                if (proof >= proofLimit || disproof >= disproofLimit || proof == 0 || disproof == 0 || makes > limit) {
                    store(me, proof, disproof);
                    return;
                }
                int near = second >= INFINITE ? INFINITE : second + 1 + second / 4;
                int childProofLimit;
                int childDisproofLimit;
                if (attacker) {
                    childProofLimit = Math.min(proofLimit, near);
                    childDisproofLimit = Math.min(INFINITE, disproofLimit - disproof + childDisproof[bestIndex]);
                } else {
                    childDisproofLimit = Math.min(disproofLimit, near);
                    childProofLimit = Math.min(INFINITE, proofLimit - proof + childProof[bestIndex]);
                }
                board.makeMove(moves[bestIndex]);
                makes++;
                search(board, !attacker, plies - 1, ply + 1, childProofLimit, childDisproofLimit);
                board.unmakeMove();
                if (slot(childKeys[bestIndex]) < 0) {
                    store(me, proof, disproof);
                    return;
                }
            }
        }

        /** Drawn by the fifty-move rule or a third occurrence. Asked only of positions that are not checkmate. */
        private boolean drawn(Board board, int ply) {
            // The queried position itself (ply 0) is the last one of the history, so it is drawn when the history holds it
            // three times. A later position is drawn when the history already holds it twice.
            return board.getHalfmoveClock() >= 100
                    || history.getOrDefault(board.getZobristHash(), 0) >= (ply == 0 ? 3 : 2);
        }

        /** True if the node is a forced mate. Used for the tree only, so without the query's budget. */
        private boolean proves(Board board, boolean attacker, int plies, int ply) {
            int slot = slot(key(board, plies));
            if (slot < 0 || proofNumbers[slot] != 0 && disproofNumbers[slot] != 0) {
                long saved = limit;
                limit = Long.MAX_VALUE;
                search(board, attacker, plies, ply, INFINITE, INFINITE);
                limit = saved;
                slot = slot(key(board, plies));
            }
            return slot >= 0 && proofNumbers[slot] == 0;
        }

        /**
         * The proof tree below a proved node, with the mating side to move. It takes any proved move, not a shortest one,
         * which would cost many times the search. So a line of the tree could in principle pass a position a third time,
         * which mate_moves.py rejects: that run has no verdict. It did not happen in 2,342 proofs (record of 2026-12-28).
         */
        private String attackerTree(Board board, int plies, int ply) {
            Choice choice = anyMove(board, plies, ply);
            board.makeMove(choice.move());
            String replies = defenderTree(board, choice.plies(), ply + 1);
            board.unmakeMove();
            return "[\"" + uci(choice.move()) + "\"," + replies + "]";
        }

        private String defenderTree(Board board, int plies, int ply) {
            int[] moves = moveStack[ply];
            int count = MovesGenerator.generate(board, moves);
            StringBuilder tree = new StringBuilder("{");
            for (int i = 0; i < count; i++) {
                board.makeMove(moves[i]);
                tree.append(i == 0 ? "\"" : ",\"").append(uci(moves[i])).append("\":")
                        .append(attackerTree(board, plies - 1, ply + 1));
                board.unmakeMove();
            }
            return tree.append('}').toString();
        }

        /** A move that mates within the plies left, and the plies its proof takes. */
        private record Choice(int move, int plies) {
        }

        /** A move the table already holds as proved, the quickest of those first; else the first that a search proves. */
        private Choice anyMove(Board board, int plies, int ply) {
            int[] moves = moveStack[ply];
            int count = MovesGenerator.generate(board, moves);
            for (int after = 0; after < plies; after += 2) {
                for (int i = 0; i < count; i++) {
                    board.makeMove(moves[i]);
                    int slot = slot(key(board, after));
                    board.unmakeMove();
                    if (slot >= 0 && proofNumbers[slot] == 0) {
                        return new Choice(moves[i], after);
                    }
                }
            }
            for (int i = 0; i < count; i++) {
                board.makeMove(moves[i]);
                boolean mates = proves(board, false, plies - 1, ply + 1);
                board.unmakeMove();
                if (mates) {
                    return new Choice(moves[i], plies - 1);
                }
            }
            throw new IllegalStateException("no mating move found in a proved position: " + board.toFen());
        }

        /** The table key. The halfmove clock enters only when the fifty-move rule can reach into the plies left. */
        private static long key(Board board, int plies) {
            int clock = board.getHalfmoveClock();
            long hash = board.getZobristHash() ^ plies * 0x9E3779B97F4A7C15L
                    ^ (clock + plies >= 100 ? (clock + 1) * 0xA24BAED4963EE407L : 0L);
            hash *= 0xD6E8FEB86659FD93L;
            hash ^= hash >>> 32;
            return hash == 0 ? 1 : hash;
        }

        private int slot(long key) {
            int home = (int) (key >>> 40) & ((1 << TABLE_BITS) - 1);
            for (int probe = 0; probe < PROBES; probe++) {
                int slot = (home + probe) & ((1 << TABLE_BITS) - 1);
                if (keys[slot] == key) {
                    return slot;
                }
            }
            return -1;
        }

        /** Takes the node's own slot or an empty one, else an unsolved one, else the first. */
        private void store(long key, int proof, int disproof) {
            int home = (int) (key >>> 40) & ((1 << TABLE_BITS) - 1);
            int target = home;
            for (int probe = 0; probe < PROBES; probe++) {
                int slot = (home + probe) & ((1 << TABLE_BITS) - 1);
                if (keys[slot] == key || keys[slot] == 0) {
                    target = slot;
                    break;
                }
                if (proofNumbers[slot] != 0 && disproofNumbers[slot] != 0) {
                    target = slot;
                }
            }
            keys[target] = key;
            proofNumbers[target] = proof;
            disproofNumbers[target] = disproof;
        }

        private static int find(Board board, String wanted) {
            int[] moves = new int[256];
            int count = MovesGenerator.generate(board, moves);
            for (int i = 0; i < count; i++) {
                if (uci(moves[i]).equals(wanted)) {
                    return moves[i];
                }
            }
            throw new IllegalArgumentException("illegal move " + wanted + " in " + board.toFen());
        }

        private static String uci(int move) {
            String promotion = switch (Move.flag(move)) {
                case Move.FLAG_PROMO_Q -> "q";
                case Move.FLAG_PROMO_R -> "r";
                case Move.FLAG_PROMO_B -> "b";
                case Move.FLAG_PROMO_N -> "n";
                default -> "";
            };
            return square(Move.from(move)) + square(Move.to(move)) + promotion;
        }

        private static String square(int index) {
            return "" + (char) ('a' + index % 8) + (8 - index / 8);
        }
    }
}
