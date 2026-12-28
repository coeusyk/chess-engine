package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Move;
import coeusyk.game.chess.core.movegen.MovesGenerator;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.URL;
import java.util.List;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Tag("regression")
class SearchRegressionTest {

    private static final int DEFAULT_DEPTH = 8;

    // ── Tactical positions (10) ──────────────────────────────────────
    // All are mate-in-1 or an undefended free piece — engine finds instantly.

    // T1: Back-rank mate — White Rook delivers Re8# (8 pieces).
    // Correct: e1e8
    static final String T1_FEN = "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1";

    // T2: Back-rank mate — Rd8# traps the enemy king (3 pieces).
    // WK(g6) covers g7/h7/f7; Rd8 covers entire rank 8. Correct: d1d8
    static final String T2_FEN = "7k/8/6K1/8/8/8/8/3R4 w - - 0 1";

    // T3: King outpost — Kf6 sets up unstoppable Rh8# (3 pieces).
    // Rh8 is only a check (BK can take the rook); Kf6 followed by Rh8# is forced mate. Correct: g6f6
    static final String T3_FEN = "6k1/8/6KR/8/8/8/8/8 w - - 0 1";

    // T4: Rook corridor mate — Rb1# (3 pieces).
    // WK(g3) covers g2/h2; Rb1 covers entire rank 1. Correct: b2b1
    static final String T4_FEN = "8/8/8/8/8/6K1/1R6/7k w - - 0 1";

    // T5: Pawn promotes to queen with check — a8=Q# (3 pieces).
    // WK(c1) covers b1/b2; Qa8 covers file-a. Correct: a7a8q
    static final String T5_FEN = "8/P7/8/8/8/8/8/k1K5 w - - 0 1";

    // T6: Free rook capture — Qxd2 wins an undefended rook (4 pieces).
    // Correct: d1d2
    static final String T6_FEN = "8/8/5k2/8/8/8/3r4/K2Q4 w - - 0 1";

    // T7: Free bishop capture — Bxc4 wins an undefended bishop (4 pieces).
    // WB on f1 captures Bc4 diagonally via f1-e2-d3-c4. Correct: f1c4
    static final String T7_FEN = "8/8/4k3/8/2b5/8/8/4KB2 w - - 0 1";

    // T8: Free rook capture — Rxe3 wins an undefended rook (4 pieces).
    // Correct: e1e3
    static final String T8_FEN = "8/8/4k3/8/8/4r3/8/4R1K1 w - - 0 1";

    // T9: Free knight capture — Nxf4 wins an undefended knight (4 pieces).
    // Correct: d3f4
    static final String T9_FEN = "8/8/4k3/8/5n2/3N4/8/4K3 w - - 0 1";

    // T10: Free bishop capture — Rxd3 wins an undefended bishop (4 pieces).
    // Correct: d1d3
    static final String T10_FEN = "8/8/4k3/8/8/3b4/8/3RK3 w - - 0 1";

    // ── Positional positions (10) ────────────────────────────────────
    // All are K+P vs K endgames (3–5 pieces) — engine determines best plan.

    // P1: Passed pawn — White pushes the f-passer toward promotion (3 pieces).
    static final String P1_FEN = "8/5k2/8/5P2/8/8/8/4K3 w - - 0 1";

    // P2: K+P vs K — White king and pawn vs lone king (4 pieces).
    static final String P2_FEN = "8/8/2k5/8/2KP4/8/8/8 w - - 0 1";

    // P3: K+P vs K with black out of square — White wins (4 pieces).
    static final String P3_FEN = "8/8/8/8/4k3/8/3PK3/8 w - - 0 1";

    // P4: K+P vs K — king escorts pawn from the front (4 pieces).
    static final String P4_FEN = "8/8/3k4/8/3PK3/8/8/8 w - - 0 1";

    // P5: Two connected passed pawns vs king — push the c/b pawns (5 pieces).
    static final String P5_FEN = "8/8/3k4/8/1PP5/8/8/2K5 w - - 0 1";

    // P6: K+2P vs K — two pawns escort plan (4 pieces).
    static final String P6_FEN = "8/8/4k3/8/4KP2/8/8/8 w - - 0 1";

    // P7: White passed pawn nearly promoting vs lone king (4 pieces).
    static final String P7_FEN = "8/3P4/8/8/8/8/8/3K1k2 w - - 0 1";

    // P8: Two kingside pawns vs king — advance correctly to avoid stalemate (5 pieces).
    static final String P8_FEN = "8/8/8/8/6k1/8/6PP/6K1 w - - 0 1";

    // P9: King centralization with pawn — advance plan (4 pieces).
    static final String P9_FEN = "8/8/3k4/8/8/3KP3/8/8 w - - 0 1";

    // P10: K+P vs K — break opposition with king sidestep (4 pieces).
    static final String P10_FEN = "8/8/8/4k3/4P3/4K3/8/8 w - - 0 1";

    // ── Endgame positions (10) ───────────────────────────────────────
    // All are 3–6 piece theoretical endings — fast at depth 8.

    // E1: KQ vs K — queen and king drive lone king to the edge (3 pieces).
    static final String E1_FEN = "4k3/8/8/8/8/8/8/4KQ2 w - - 0 1";

    // E2: KR vs K — rook cuts off the enemy king, box it in (3 pieces).
    static final String E2_FEN = "4k3/8/8/8/8/8/8/4KR2 w - - 0 1";

    // E3: KRP vs K — rook + passed pawn vs lone king, easy win (5 pieces).
    static final String E3_FEN = "8/8/5k2/8/5P2/8/8/5RK1 w - - 0 1";

    // E4: K+P opposition — White uses opposition to escort pawn (4 pieces).
    static final String E4_FEN = "8/8/4k3/8/4K3/4P3/8/8 w - - 0 1";

    // E5: Rook behind passed pawn — engine advances king or pawn (5 pieces).
    static final String E5_FEN = "8/4k3/8/4P3/8/8/R7/4K3 w - - 0 1";

    // E6: Two connected passed pawns vs distant king (5 pieces) — advance pawns.
    static final String E6_FEN = "8/8/8/5k2/1PP5/8/2K5/8 w - - 0 1";

    // E7: KBN vs K — drive king toward a corner (4 pieces).
    static final String E7_FEN = "8/8/8/4k3/8/8/1K1NB3/8 w - - 0 1";

    // E8: Rook vs pawn race — both sides have a pawn; rook side wins (6 pieces).
    static final String E8_FEN = "7k/p7/8/8/8/8/7P/6RK w - - 0 1";

    // E9: King + pawn advance with support (4 pieces).
    static final String E9_FEN = "8/8/8/3k4/3P4/3K4/8/8 w - - 0 1";

    // E10: Philidor position — Black defends with third-rank rook check (5 pieces, Black to move).
    static final String E10_FEN = "8/8/5KPk/8/8/8/r7/5R2 b - - 0 1";

    // ── Q-search horizon regression (Issue #138) ─────────────────────
    // Regression game: chess.com/game/computer/1061637955 (2026-04-08)
    // Vex (Black) had forced mate-in-5 via 45...Bc2! but drew by perpetual.
    // FEN: position after 44...Qf2+ 45.Kh1 (Black to move).
    // White: Kh1 Qg1 Bh3 | Black: Kh8 Qf2 Ng4 Bc2 + pawns g7/h7.
    // Mating line: 45...Bc2 46.Bxg7+ Kxg7 47.Bxg4 Bxe4+ 48.Bf3 Bxf3#
    // Engine must not return a draw/repetition score — eval must be > +200cp for Black.
    static final String Q1_FEN = "7k/6pp/8/8/6n1/7B/2b2q2/6QK b - - 0 45";

    @ParameterizedTest(name = "{0}")
    @MethodSource("regressionPositions")
    @Tag("regression")
    void bestMoveIsStable(String name, String fen, String expectedMove) {
        Board board = new Board(fen);
        SearchResult result = new Searcher().searchDepth(board, DEFAULT_DEPTH);
        assertPrincipalVariationIsLegal(board, result.principalVariation(), name);
        assertEquals(expectedMove, toUci(result.bestMove()),
                "Regression: bestmove changed for " + name + " | " + fen);
    }

    private static void assertPrincipalVariationIsLegal(Board board, List<Move> pv, String name) {
        for (Move move : pv) {
            boolean legal = new MovesGenerator(board).getAllMoves().stream()
                    .anyMatch(candidate -> candidate.pack() == move.pack());
            assertTrue(legal, "Illegal PV move for " + name + ": " + toUci(move));
            board.makeMove(move);
        }
    }

    static Stream<Arguments> regressionPositions() {
        return Stream.of(
            // Tactical
            Arguments.of("T1",  T1_FEN,  "e1e8"),
            Arguments.of("T2",  T2_FEN,  "d1d8"),
            Arguments.of("T3",  T3_FEN,  "g6f6"),
            Arguments.of("T4",  T4_FEN,  "b2b1"),
            Arguments.of("T5",  T5_FEN,  "a7a8q"),
            Arguments.of("T6",  T6_FEN,  "d1d2"),
            Arguments.of("T7",  T7_FEN,  "f1c4"),
            Arguments.of("T8",  T8_FEN,  "e1e3"),
            Arguments.of("T9",  T9_FEN,  "d3f4"),
            Arguments.of("T10", T10_FEN, "d1d3"),
            // Positional
            // P1: 8/5k2/8/5P2/8/8/8/4K3 — Ke1 vs Kf7 blockading f5-passer. Theoretical draw
            //     (BK reaches a key square before WK can support). Draw detection now returns 0
            //     for all king-cycling paths. Updated 2026-04-02: draw detection scoring 0 makes e1d2 preferred.
            //     Reverted to v0.5.4 eval baseline: depth-8 preference returns to e1d2 (king advance).
            //     Both f5f6 and e1d2 are equivalent continuations.
            //     Updated 2026-04-10: Phase 13 tuner-overhaul eval changes shift depth-8 PST gradient;
            //     e1e2 (king toward d2/e2 approach corridor) becomes preferred. Both e1d2 and e1e2 win.
            //     Reverted 2026-04-10: eval-mode PSTs reverted (issue #141 post-mortem); depth-8
            //     preference returns to e1d2. Both e1d2 and e1e2 are equivalent king advances.
            // KPK table: a draw in Syzygy, so every move that keeps it scores 0 and the first one stays. e1e2 keeps it.
            Arguments.of("P1",  P1_FEN,  "e1e2"),
            // KPK table: a draw in Syzygy, so every move that keeps it scores 0 and the first one stays. c4c3 keeps it.
            Arguments.of("P2",  P2_FEN,  "c4c3"),
            // P3: 8/8/8/8/4k3/8/3PK3/8 — Ke2+Pd2 vs Ke4. Both d2d3 (pawn advance) and e2f2
            //     (king sidestep) win. Draw detection penalises king-cycling paths from e2f2;
            //     engine prefers d2d3 to avoid repetitions in the search subtree.
            //     Updated 2026-04-02: draw detection shifts preference to d2d3.
            //     Reverted to v0.5.4 eval baseline: depth-8 preference returns to d2d3 (pawn advance).
            //     Both e2d1 and d2d3 are winning continuations; choice is eval-dependent.
            Arguments.of("P3",  P3_FEN,  "d2d3"),
            Arguments.of("P4",  P4_FEN,  "d4d5"),
            // P5: 8/8/3k4/8/1PP5/8/8/2K5 — Kc1+Pb4c4 vs Kd6. Both b4b5 (pawn push) and
            //     c1c2 (king advance) win; BK cannot cover both pawns. Tuned eval (v0.4.9
            //     Texel run) raises king-support PST weights, shifting preference to c1c2.
            //     Updated 2025-07-14: Texel tuning v0.4.9 shifts preference to c1c2.
            //     Updated 2026-04-03: cheap bitboard hanging-piece penalty (isSquareAttackedBy,
            //     50 cp fixed) slightly reweights pawn-advance paths; c4c5 becomes preferred.
            //     Both c1c2 and c4c5 win; choice is eval-dependent.
            //     Updated 2026-04-03: proportional penalty reverted (SPRT: -25.4 Elo, LOS 0.0%);
            //     constant 50 cp restored; depth-8 preference returns to c4c5.
            //     Updated Phase 9B #113: LMR formula update (log2-based, moveIndex >= 4) shifts
            //     depth-8 reduction pattern; c1c2 becomes preferred. Both c4c5 and c1c2 win.
            //     Reverted to v0.5.4 eval baseline: depth-8 preference returns to c1c2 (king advance).
            //     Both c4c5 and c1c2 are winning continuations; choice is eval-dependent.
            //     Updated 2026-04-10: Phase 13 tuner-overhaul eval changes (king PST & mobility)
            //     shift depth-8 preference to c1b2 (king approaches b-pawn). All of c1c2, c1b2,
            //     c4c5 win; choice is eval-dependent.
            //     Reverted 2026-04-10: eval-mode PSTs reverted (issue #141 post-mortem); depth-8
            //     preference returns to c1c2. All of c1c2, c1b2, c4c5 win; equivalent.
            //     Updated 2026-04-10: CLOP phase-13 params baked in (K=2,B=1,R=7,Q=3,H=73,T=17).
            //     Eval shift causes depth-8 preference to move to b4b5 (pawn push). All of
            //     c1c2, c1b2, c4c5, b4b5 win; choice is eval-dependent.
            //     Updated 2026-04-10: Reverted king safety weights to pre-CLOP (K=5,B=3,R=9);
            //     fixed ATK_WEIGHT_QUEEN from -1 to +5; kept TEMPO=17, HANGING=52.
            //     Depth-8 preference shifts to c1d2 (king activation). All of c1c2, c1d2,
            //     c1b2, c4c5, b4b5 win; choice is eval-dependent.
            //     Updated 2026-04-12: two-phase CLOP baked in (Q=0 K=6 B=2 R=12 H=40 T=17).
            //     Lower hanging penalty (52→40) and higher rook attack weight (9→12) slightly
            //     shift depth-8 king-advance ordering toward b4b5 (pawn push). All of
            //     c1c2, c1d2, c1b2, c4c5, b4b5 win; choice is eval-dependent.
            //     Updated Phase 14 A-4: ASPIRATION_INITIAL_DELTA_CP 50→25 shifts TT ordering;
            //     depth-8 preference returns to c1d2 (king activation). All of c1c2, c1d2,
            //     c1b2, c4c5, b4b5 win; choice is eval-dependent.
            // Phase 21 PVS changes the depth-8 preference to c1b2. At depth 9 it keeps
            // the same score and continuation structure as c1d2; both king approaches win.
            // Bounded quiet history changes the depth-8 order of equally winning king approaches: c1d2 is
            // played, as under Phase 14 A-4 above. c1b2, c1c2, c1d2, c4c5 and b4b5 all win.
            // The blockade correction (a passed pawn blocked by an enemy piece keeps half its rank bonus) moves the depth-8
            // choice to b4b5. The depth probe agrees that all the pawn and king moves win: depth 8 b4b5 +317, depth 12 c4c5 +403,
            // depth 14 c1c2 +485 (c1d2 +327, +425, +493 before).
            // KPK table: lines that lose one pawn are now judged exactly, which moves the depth-8 choice to c1c2 (+353). Both win in Syzygy.
            Arguments.of("P5",  P5_FEN,  "c1c2"),
            // KPK table: a draw in Syzygy, so every move that keeps it scores 0 and the first one stays. e4e3 keeps it.
            Arguments.of("P6",  P6_FEN,  "e4e3"),
            // P7: 8/3P4/8/8/8/8/8/3K1k2 — Kd1+Pd7 vs Kf1. d7d8q (immediate promotion)
            //     and d1d2 (king advance toward f1 before promoting) both win. d7d8q gains
            //     a queen at once; d1d2 brings the king one step closer for the KQK mate
            //     before promoting, which the mop-up eval rates higher at depth 8.
            //     Updated 2026-04-01: new eval terms reward immediate promotion → d7d8q.
            //     Reverted to v0.5.4 eval baseline: higher queen value (1200) makes immediate
            //     promotion d7d8q preferred over d1d2. Both d7d8q and d1d2 are winning; equivalent.
            //     With late move pruning (candidate) the depth-8 default searcher plays d1d2 (1276 cp, against 1290 cp
            //     for d7d8q without it); at depths 9 and 10 it plays d7d8q again (1317 and 1323 cp). Pruning only acts
            //     below the promotion, where White has a queen, so the choice moved and the winning evaluation did not.
            //     A PV node no longer returns an exact table score from inside its window (#267), which moved
            //     the depth-8 choice back to d7d8q. Both moves win, so the winning evaluation did not change.
            //     KPK table: d1d2 again at depth 8 (1276 cp). At depths 9 and 10 it plays d7d8q
            //     (1301 and 1323 cp). Both win in Syzygy.
            //     Continuation history with late quiet pruning: d7d8q at depth 8 (1299 cp) and at 9, 10, 12 and 14, where
            //     from depth 10 it reports the mate in 6 that Syzygy's distance gives (11 half-moves). Both moves win.
            Arguments.of("P7",  P7_FEN,  "d7d8q"),
            // P8: 8/8/8/8/6k1/8/6PP/6K1 — Kg1+Pg2h2 vs Kg4. Both g1f2 (king activation)
            //     and h2h3 (pawn advance) win in K+2P vs K. Draw detection penalises cycles
            //     that keep the king on g1, making g1f2 score higher at depth 8.
            //     Updated 2026-04-02: draw detection shifts preference to g1f2.
            Arguments.of("P8",  P8_FEN,  "g1f2"),
            // P9: 8/8/3k4/8/8/3KP3/8/8 — Kd3+Pe3 vs Kd6. d3d4 (centralise toward d5
            //     key square) and d3e4 (escort pawn) both win. Tuned eval (v0.4.9 Texel
            //     run) shifts preference to d3d4 via PST and mobility changes.
            //     Updated 2025-07-14: Texel tuning v0.4.9 shifts preference to d3d4.
            //     Updated 2026-04-03: cheap bitboard hanging-piece penalty (50 cp fixed)
            //     shifts depth-8 preference to d3e4. Both d3d4 and d3e4 win; equivalent.
            //     Updated 2026-04-03: proportional penalty reverted (SPRT: -25.4 Elo, LOS 0.0%);
            //     constant 50 cp restored; depth-8 preference returns to d3e4.
            //     Updated Phase 9B #113: LMR formula update (log2-based, moveIndex >= 4) shifts
            //     depth-8 reduction pattern; d3d4 becomes preferred. Both d3d4 and d3e4 win.
            //     Reverted to v0.5.4 eval baseline: depth-8 preference returns to d3d4 (king
            //     centralises toward d5 key square). All of d3d4, d3e4, d3c4 win; equivalent.
            //     Reverted 2026-04-10: eval-mode PSTs reverted (issue #141 post-mortem); depth-8
            //     preference shifts to d3e4 (escort). All of d3d4, d3e4, d3c4 win; equivalent.
            //     Updated 2026-04-10: CLOP phase-13 params baked in (K=2,B=1,R=7,Q=3,H=73,T=17).
            //     Eval shift returns depth-8 preference to d3d4 (centralise toward d5 key square).
            //     All of d3d4, d3e4, d3c4 win; equivalent.
            Arguments.of("P9",  P9_FEN,  "d3d4"),
            // P10: e3d3 and e3f3 are symmetric king moves to break direct e-file opposition.
            //      Both win; choice is eval-dependent (d3/f3 equidistant for central pawn).
            //      Updated 2026-04-03: SEE-based hanging-piece penalty reverted to cheap
            //      bitboard-only form (50 cp fixed); 1-cp asymmetry reverts to e3d3 at depth 8.
            //      Both e3d3 and e3f3 are provably equivalent.
            //      Updated Phase 9B #113: LMR formula update (log2-based, moveIndex >= 4) shifts
            //      depth-8 reduction pattern; e3f3 becomes preferred. Provably equivalent to e3d3.
            //     Reverted to v0.5.4 eval baseline: depth-8 preference returns to e3f3.
            //     Both e3d3 and e3f3 are provably equivalent king moves.
            // Phase 21 PVS chooses the mirror-equivalent e3d3 at depth 8; depth 9 returns
            // to e3f3 with the same score and PV as the control.
            // The blockade correction moves the depth-8 choice to the mirror-equivalent e3d3 (the base build also plays e3d3
            // at depths 12 and 14, +233 both).
            // KPK table: a draw in Syzygy, so every move that keeps it scores 0 and the first one stays. e3f3 mirrors e3d3.
            Arguments.of("P10", P10_FEN, "e3f3"),
            // Endgame
            // E1: 4k3/8/8/8/8/8/8/4KQ2 — KQ vs K. f1f6 (queen to 6th rank, restricts
            //     BK to ranks 7-8) is a textbook technique; f1b5 also wins. Tuned eval
            //     (v0.4.9 Texel run) raises queen mobility+PST, preferring f1f6.
            //     Updated 2025-07-14: Texel tuning v0.4.9 shifts preference to f1f6.
            //     Updated Phase 11 #125: doubled MopUp edge/proximity weights (10→20, 4→8)
            //     and draw contempt (+/-20 cp) change the depth-8 gradient. f1d3 (queen
            //     diagonal activation toward center) emerges as preferred. Both f1f6 and
            //     f1d3 are winning KQK continuations; the ordering is eval-dependent.
            //     Updated Texel run-2: new PST values revert depth-8 preference to f1f6
            //     (queen restriction to 6th rank — textbook KQK technique). Both are winning.
            //     Reverted to v0.5.4 eval + v0.5.4 Searcher + v0.5.4 MopUp: f1f6 (textbook
            //     restriction technique). Both f1f6 and f1d3 win; equivalent KQK continuations.
            //     Updated 2026-04-10: Phase 13 tuner-overhaul eval changes shift depth-8 queen
            //     placement preference to f1b5 (queen to bishop-5 diagonal — restricts BK from
            //     d7/e6). Both f1f6 and f1b5 are winning KQK continuations; equivalent.
            //     Reverted 2026-04-10: eval-mode PSTs reverted (issue #141 post-mortem); depth-8
            //     preference returns to f1f6 (textbook 6th-rank restriction). Both win; equivalent.
            //     Updated Phase 14 A-4: ASPIRATION_INITIAL_DELTA_CP 50→25 shifts TT ordering;
            //     depth-8 preference shifts to f1b5 (queen to bishop-5 diagonal — restricts BK
            //     from d7/e6). Both f1f6 and f1b5 are winning KQK continuations; equivalent.
            //     Updated P18-1: repairing null-subtree current-hash restoration changes the
            //     deterministic TT path and selects f1c4. The score remains 1308 cp; both moves
            //     are winning KQK continuations.
            //     Updated P18-4: stopping root search at a valid fail-high removes the old
            //     invalid-window sibling work. The deterministic path returns to f1f6 at
            //     1303 cp; f1f6 and f1c4 are both winning KQK continuations.
            //     With reverse futility pruning and the shared-row history together the depth-8 default searcher
            //     plays f1b5 (the position after it scores about +1432 cp for White at depth 14, against about +1330
            //     after f1f6); both win, and the UCI depth 10 and 12 root search still plays f1f6.
            //     With late move pruning (candidate) the depth-8 default searcher plays f1f6 again (1303 cp, against
            //     1308 cp for f1b5 without it, and the same move at depths 6 to 10); both win.
            //     Continuation history reorders the quiets and depth 8 plays f1b5 again (1305 cp, and the same move at depths 9, 10
            //     and 12 to 15). Syzygy: both win, with 16 half-moves left after f1b5 and 14 after f1f6, and 18 of the 20 legal
            //     moves win. Without the feature the search proves its mate in ten at depth 15 with f1b5 too.
            //     With late quiet pruning as well, depth 8 plays f1f6 (1303 cp), and so do depths 9, 10 and 12. It is the
            //     shorter win in the tablebase, 14 half-moves left against 16.
            Arguments.of("E1",  E1_FEN,  "f1f6"),
            // E2: 4k3/8/8/8/8/8/8/4KR2 — KR vs K.  f1f6 (rook-to-6th restriction) and
            //     e1d2 (king activation toward centre) both win; known theoretical equivalence.
            //     Updated 2026-04-03: cheap bitboard hanging-penalty (replacing SEE-based form)
            //     reverts depth-8 preference to f1f6.
            //     Updated Phase 11 #125: doubled MopUp weights and draw contempt shift the
            //     depth-8 evaluation. e1e2 (king toward centre — standard KRK first step)
            //     is now preferred. Both e1e2 and f1f6 are correct KRK technique.
            //     Reverted to v0.5.4 eval + v0.5.4 Searcher + v0.5.4 MopUp: f1f6 (textbook
            //     rook restriction). Both f1f6, e1e2, f1f3 are correct KRK continuations.
            //     Updated 2026-04-10: CLOP-tuned params (TEMPO 21→12, ATK_WEIGHT_ROOK 5→9).
            //     Reduced TEMPO lowers side-to-move bonus, shifting depth-8 king-activation
            //     preference toward e1e2 (approach corridor). Both e1e2 and f1f6 win by
            //     standard KRK technique; neither is an error.
            //     Reverted 2026-04-10: eval-mode PSTs reverted (issue #141 post-mortem); depth-8
            //     preference returns to f1f6 (textbook 6th-rank restriction). Both win; equivalent.
            //     Updated 2026-04-10: CLOP phase-13 params baked in (K=2,B=1,R=7,Q=3,H=73,T=17).
            //     Higher TEMPO (12→17) and lower R/higher Q shift depth-8 king-activation
            //     preference to e1e2 (approach corridor). Both e1e2 and f1f6 win; equivalent.
            //     Updated 2026-04-10: Reverted king safety weights to pre-CLOP (K=5,B=3,R=9);
            //     fixed ATK_WEIGHT_QUEEN from -1 to +5; kept TEMPO=17, HANGING=52.
            //     Depth-8 preference returns to f1f6 (textbook 6th-rank restriction).
            //     Both e1e2 and f1f6 are correct KRK technique; equivalent.
            // Phase 21 PVS chooses king activation e1d2. At depths 9 and 10 the control
            // also selects a king-activation move (e1e2), with scores within 4 cp.
            Arguments.of("E2",  E2_FEN,  "f1f6"),
            Arguments.of("E3",  E3_FEN,  "f4f5"),
            // E4: e4d4 and e4f4 are symmetric king moves to break e-file direct opposition.
            //     Both win; equivalent by symmetry for a central pawn.
            //     Updated 2026-04-03: cheap bitboard hanging-penalty (replacing SEE-based form)
            //     reverts depth-8 preference to e4d4. Equivalent by symmetry.
            //     Updated Phase 13 PST tuning: symmetric preference shifts to e4f4. Both win.
            //     Reverted 2026-04-10: eval-mode PSTs reverted (issue #141 post-mortem); depth-8
            //     preference returns to e4d4 (symmetric equivalent; both win by opposition).
            //     Updated 2026-04-10: CLOP phase-13 params baked in (K=2,B=1,R=7,Q=3,H=73,T=17).
            //     Eval shift returns preference to e4f4. Both e4d4 and e4f4 win; equivalent.
            //     Updated 2026-04-12: final two-phase CLOP baked in (Q=0,K=6,B=2,R=12,H=40,T=17).
            //     e4f4 preference confirmed preserved under final production params.
            //     The blockade correction moves the depth-8 choice to the mirror-equivalent e4d4 (the base build also plays
            //     e4d4 at depths 12 and 14, +218 both).
            // KPK table: a draw in Syzygy, so every move that keeps it scores 0 and the first one stays. e4f4 mirrors e4d4.
            Arguments.of("E4",  E4_FEN,  "e4f4"),
            // Phase 21 PVS chooses Ra6 at depths 8 and 9 (scores +844/+876 versus +989/+1768
            // for Ra2-e2). Its depth-9 PV is truncated to this one legal move. At depth 10
            // the candidate returns to Ra2-e2, 44 cp below the control's Ke1-f1.
            // Late quiet pruning on the static value moves the depth-8 choice from a2a6 back to a2e2. a2e2 keeps the win: the
            // black king on e7 touches neither the rook nor the pawn, so neither can be taken, and Black is not stalemated.
            // White keeps a rook and a pawn against a bare king, and the rook stands behind the pawn and defends it when the
            // king comes to e6.
            // Probed after the move (Classical, Hash 64, one thread, 25 s): a mate in 9 for White at depth 14 with the
            // rule and a mate in 8 at depth 13 on develop. After a2a6 neither reports a mate in that time (depth 18 and 15).
            // With continuation history as well, depth 8 plays a2a6 (843 cp). Depths 9, 10, 12 and 14 play a2e2, with a mate in
            // 10 at depth 14. Both win in the tablebase, with 20 half-moves left after a2a6 and 16 after a2e2.
            Arguments.of("E5",  E5_FEN,  "a2a6"),
            // E6: 8/8/8/5k2/1PP5/8/2K5/8 — Kc2+Pb4c4 vs Kf5. Both b4b5 and c4c5 advance
            //     connected pawns; BK on f5 is far from both.
            //     Updated 2026-04-03: SEE-based hanging-piece penalty (gain/4) causes a small
            //     positional shift in pawn-advance evaluation; the black king at f5 is slightly
            //     closer to c4 (|Δcol|=2) than b4 (|Δcol|=3), making c4 look fractionally more
            //     "at risk". Advancing c4c5 first removes that minor hanging-piece asymmetry.
            //     Both pawn advances are correct; c4c5 updated as new preferred order.
            //     Updated Phase 9B #113: LMR formula update (log2-based, moveIndex >= 4) shifts
            //     depth-8 reduction pattern; b4b5 becomes preferred. Both b4b5 and c4c5 win.
            //     KPK table: c4c5 at depth 8 (+394), b4b5 at depth 12 (+539). Both win in Syzygy.
            Arguments.of("E6",  E6_FEN,  "c4c5"),
            // E7: b2c3 (king advance toward enemy king on e5) is also valid KBN vs K
            //     technique. Both b2c3 and d2f3 (knight centralisation) win; move order
            //     is eval-dependent. Updated 2026-04-01: new eval terms prefer king advance.
            //     Updated 2026-04-12: two-phase CLOP baked in (Q=0 K=6 B=2 R=12 H=40 T=17).
            //     Knight weight bump (5→6) slightly raises knight-centralisation scores;
            //     depth-8 preference shifts to d2f3 (knight to f3, attacks e5+h4). Both
            //     b2c3 and d2f3 are correct KBN technique; choice is eval-dependent.
            //     Updated 2026-04-25: Phase 14 asymmetry fixes (pawn-attack perspective +
            //     opposite-flank defender scaling) rebalance king-safety/mobility terms;
            //     depth-8 preference shifts back to b2c3 (king centralisation). Both b2c3
            //     and d2f3 remain valid KBN winning technique; ordering is eval-dependent.
            //     With reverse futility pruning and the shared-row history together the depth-8 default searcher
            //     plays d2c4 (+787 cp for White after it at depth 14, against +768 to +778 for b2c3); both are KBN
            //     winning technique and the move is order-dependent.
            //     With late move pruning (candidate) the depth-8 default searcher plays b2c3 (767 cp, against 759 cp for
            //     d2c4 without it; b2c3 is also its choice at depths 7, 9 and 10, with scores 765 to 773 cp); both are
            //     KBN technique and the move is order-dependent.
            Arguments.of("E7",  E7_FEN,  "b2c3"),
            // E8: 7k/p7/8/8/8/8/7P/6RK — Kh1+Rg1+Ph2 vs Kh8+Pa7. g1g5 (active rook,
            //     centralises to 5th rank) and h2h4 (pawn race) both win. Choice is eval-dependent.
            //     Updated 2026-04-02: new terms shift preference to g1g5.
            //     Updated Phase 10 #10.5: Texel-tuned piece bonuses (rook7thEg 23→32) shift
            //     depth-8 preference to h2h4. Both g1g5/g1g6 and h2h4 are winning continuations.
            //     Updated Phase 13 PST tuning: preference shifts back to g1g5. Both are winning.
            //     Updated 2026-04-10: Reverted king safety weights to pre-CLOP (K=5,B=3,R=9);
            //     fixed ATK_WEIGHT_QUEEN from -1 to +5; kept TEMPO=17, HANGING=52.
            //     Depth-8 preference shifts to h2h4 (pawn race). Both g1g5 and h2h4 win; equivalent.
            //     Updated 2026-04-12: two-phase CLOP baked in (Q=0 K=6 B=2 R=12 H=40 T=17).
            //     Higher rook weight (9→12) increases rook-activity evaluation; rook activation
            //     g1g5 (centralising rook to 5th) is now preferred over pawn push h2h4.
            //     Both g1g5 and h2h4 win; choice is eval-dependent.
            Arguments.of("E8",  E8_FEN,  "g1g5"),
            Arguments.of("E9",  E9_FEN,  "d3e3"),
            Arguments.of("E10", E10_FEN, "a2a6")
        );
    }

    // ── Draw-failure regression gate — Phase 12 (#129) ──────────────
    // Loads FENs from draw_failures.epd and asserts the engine does NOT
    // return a neutral score (0 cp) at depth 12. Each FEN is a position where
    // an older engine version drew by repetition despite being clearly winning.

    private static final int DRAW_FAILURE_DEPTH = 12;

    @ParameterizedTest(name = "DrawFailure: {0}")
    @MethodSource("drawFailurePositions")
    @Tag("regression")
    void engineDoesNotDrawFromWinningPosition(String label, String fen) {
        assertSearchAvoidsDraw(label, fen);
    }

    /**
     * Negative control for {@link #assertSearchAvoidsDraw}: a dead-drawn position must trip the
     * gate. Without this the gate could be weakened to a check that never fails (#273).
     */
    @Test
    @Tag("regression")
    void drawGateRejectsADeadDrawnPosition() {
        // K+B vs K: insufficient material, so the score is 0 and the PV cannot make progress.
        assertThrows(AssertionError.class,
                () -> assertSearchAvoidsDraw("KBvK negative control", "4k3/8/8/8/8/8/8/4KB2 w - - 0 1"));
    }

    /**
     * With contempt active a repetition draw scores {@code -contemptCp} for a side that is
     * winning on material and 0 otherwise (Searcher.contemptScore). The old {@code != 0}
     * assertion therefore passed on the very draw it was meant to catch. Scores are from the
     * side to move, so a position the engine is genuinely converting scores above zero, and a
     * PV that revisits a position is a repetition line.
     */
    private static void assertSearchAvoidsDraw(String label, String fen) {
        Board board = new Board(fen);
        Searcher searcher = new Searcher();
        searcher.setContempt(Searcher.DEFAULT_CONTEMPT_CP);
        assertTrue(Searcher.DEFAULT_CONTEMPT_CP > 0, "contempt must be active for this gate");
        SearchResult result = searcher.searchDepth(board, DRAW_FAILURE_DEPTH);

        assertTrue(result.scoreCp() > 0,
                "Draw-failure position " + label + " scored " + result.scoreCp()
                        + " cp for the side to move (0 or -" + Searcher.DEFAULT_CONTEMPT_CP
                        + " is a draw score) | " + fen);

        assertPvHasNoRepetition(label, fen, result.principalVariation());
    }

    /**
     * Best effort: the returned PV can be cut short (a transposition-table cutoff clears the line
     * at that node), so a clean PV is supporting evidence, not proof of conversion. The score
     * assertion above is the primary gate; this catches the case where the PV itself cycles.
     */
    private static void assertPvHasNoRepetition(String label, String fen, List<Move> pv) {
        java.util.Set<Long> seen = new java.util.HashSet<>();
        Board replay = new Board(fen);
        seen.add(replay.getZobristHash());
        for (Move move : pv) {
            replay.makeMove(move);
            assertTrue(seen.add(replay.getZobristHash()),
                    "Principal variation repeats a position (repetition line) for " + label
                            + " | " + fen + " | pv=" + pv);
        }
    }

    /** Control for the repetition assertion: a PV that walks back to its start must trip it. */
    @Test
    @Tag("regression")
    void repetitionCheckRejectsACyclingPv() {
        String fen = "4k3/8/8/8/8/8/8/4KQ2 w - - 0 1";
        Board board = new Board(fen);
        List<Move> cycle = new java.util.ArrayList<>();
        // Qf1-g1, Ke8-d8, Qg1-f1, Kd8-e8 returns to the starting position.
        for (String uci : new String[] {"f1g1", "e8d8", "g1f1", "d8e8"}) {
            Move m = new MovesGenerator(board).getActiveMoves(board.getActiveColor()).stream()
                    .filter(c -> toUci(c).equals(uci)).findFirst().orElseThrow();
            board.makeMove(m);
            cycle.add(m);
        }
        assertThrows(AssertionError.class, () -> assertPvHasNoRepetition("cycle control", fen, cycle));
    }

    static Stream<Arguments> drawFailurePositions() throws Exception {
        URL url = SearchRegressionTest.class.getClassLoader()
                      .getResource("regression/draw_failures.epd");
        if (url == null) {
            // A missing fixture used to yield zero parameterized cases, a vacuous pass (#273).
            throw new IllegalStateException("regression/draw_failures.epd is missing from the test classpath");
        }
        try (BufferedReader br = new BufferedReader(new InputStreamReader(url.openStream()))) {
            return br.lines()
                .filter(l -> !l.isBlank() && !l.startsWith("#"))
                .map(line -> {
                    // EPD supports two FEN formats:
                    //   4-field: <pos> <side> <castling> <ep> [opcodes]
                    //   6-field: <pos> <side> <castling> <ep> <halfmove> <fullmove> [opcodes]
                    String[] parts = line.trim().split("\\s+", 7);
                    String base4 = parts[0] + " " + parts[1] + " " + parts[2] + " " + parts[3];
                    // Use clock fields if parts[4] and parts[5] are numeric
                    boolean hasClockFields = parts.length >= 6
                            && parts[4].matches("\\d+") && parts[5].matches("\\d+");
                    String fenFull = hasClockFields
                            ? base4 + " " + parts[4] + " " + parts[5]
                            : base4 + " 0 1";
                    String label = line.contains("c0 \"")
                            ? line.replaceAll(".*c0 \\\"([^\"]+)\".*", "$1") : base4;
                    return Arguments.of(label, fenFull);
                })
                .collect(java.util.stream.Collectors.toList())
                .stream();
        }
    }

    // ── Discovery: run this to capture bestmoves at depth DEFAULT_DEPTH ──

    @Test
    @org.junit.jupiter.api.Disabled("Manual discovery tool with no assertions; it cost 30 depth searches per CI run (#273)."
            + " Remove @Disabled to capture new bestmoves.")
    void discoverBestMoves() {
        String[] names = {
            "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10",
            "P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10",
            "E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10"
        };
        String[] fens = {
            T1_FEN, T2_FEN, T3_FEN, T4_FEN, T5_FEN, T6_FEN, T7_FEN, T8_FEN, T9_FEN, T10_FEN,
            P1_FEN, P2_FEN, P3_FEN, P4_FEN, P5_FEN, P6_FEN, P7_FEN, P8_FEN, P9_FEN, P10_FEN,
            E1_FEN, E2_FEN, E3_FEN, E4_FEN, E5_FEN, E6_FEN, E7_FEN, E8_FEN, E9_FEN, E10_FEN
        };

        System.out.println("=== REGRESSION BESTMOVE DISCOVERY (depth " + DEFAULT_DEPTH + ") ===");
        for (int i = 0; i < fens.length; i++) {
            try {
                Board board = new Board(fens[i]);
                Searcher searcher = new Searcher();
                long start = System.currentTimeMillis();
                SearchResult result = searcher.searchDepth(board, DEFAULT_DEPTH);
                long elapsed = System.currentTimeMillis() - start;
                String uci = result.bestMove() != null ? toUci(result.bestMove()) : "null";
                System.out.printf("RESULT %s | bestmove=%s | score=%d | time=%dms%n",
                        names[i], uci, result.scoreCp(), elapsed);
            } catch (Exception e) {
                System.out.printf("ERROR  %s | %s%n", names[i], e.getMessage());
            }
        }
        System.out.println("=== END DISCOVERY ===");
    }

    // ── Q-search horizon regression — Issue #138 ─────────────────────
    // From FEN Q1_FEN: Black bishop is already on c2 (the winning Bc2 move has been
    // played). This is Black to move with a Ng4-based mating net in place. The engine
    // must evaluate the resulting position as clearly winning for Black (> +200cp).
    // Constructed from the regression game in Issue #138, where the engine missed the
    // Bc2! continuation and drew by perpetual instead.
    // Engine must recognise it is clearly winning; eval must be > +200cp for Black.
    // (Score is returned in the active-side perspective, so positive = good for Black.)
    private static final int Q1_DEPTH = 12;

    @Test
    @Tag("regression")
    void horizonBlindnessRegression_Q1() {
        Board board = new Board(Q1_FEN);
        SearchResult result = new Searcher().searchDepth(board, Q1_DEPTH);
        assertTrue(result.scoreCp() > 200,
                "Horizon blindness regression (Issue #138): engine returned "
                + result.scoreCp() + "cp from Q1_FEN — expected > 200cp (Black winning). "
                + "Bestmove: " + (result.bestMove() != null ? toUci(result.bestMove()) : "null"));
    }

    // ── Contempt prevents repetition draw — Issue #174 ─────────────────
    // With contempt enabled, the engine must NOT return a draw score (0) from the
    // Phase 13 regression FEN where Black is clearly winning.  This test specifically
    // validates that EvalParams.CONTEMPT_THRESHOLD is applied correctly when
    // setContempt() is active — independent of Fix 2 (hanging penalty suppression).
    @Test
    @Tag("regression")
    void contemptPreventsRepetitionDrawFromWinningPosition() {
        Board board = new Board(Q1_FEN);
        Searcher searcher = new Searcher();
        searcher.setContempt(Searcher.DEFAULT_CONTEMPT_CP);
        SearchResult result = searcher.searchDepth(board, Q1_DEPTH);
        assertNotEquals(0, result.scoreCp(),
                "Contempt regression (Issue #174): engine returned neutral draw score (0) from "
                + Q1_FEN + " with contempt=" + Searcher.DEFAULT_CONTEMPT_CP + "cp. "
                + "Engine should not accept a repetition draw when winning. Bestmove: "
                + (result.bestMove() != null ? toUci(result.bestMove()) : "null"));
        assertTrue(result.scoreCp() > 0,
                "Contempt regression (Issue #174): engine should score Q1_FEN as winning for "
                + "Black with contempt enabled, got: " + result.scoreCp() + "cp");
    }

    // ── Piece-safety regression — Phase E SPRT NNUE-vs-Classical game, 2026-07-15 ──
    // Real game (issue #205/E-5 SPRT run, tools/sprt.ps1 -NewOptions EvalType=NNUE vs
    // -OldOptions EvalType=Classical, custom opening-book start position). White's queen
    // recaptured on h6 (...Qxh6), directly attacked by Black's queen on f8 via the open
    // f8-g7-h6 diagonal (g7 empty) and completely undefended (no white pawn/piece covers
    // h6). The engine, playing White in NNUE mode, replied 19.Nbd2 -- a quiet developing
    // move that ignores the hanging queen -- and lost it for free to 19...Qxh6 (eval swung
    // from +0.60/13 to +11.44/14 in the PGN).
    //
    // Standalone reproduction (this session, both EvalType=NNUE with the real E-3
    // candidate net and EvalType=Classical, cold search and with a simulated warm
    // transposition table replaying the real game's prior moves) consistently finds and
    // plays a queen-retreat move (h6g5/h6f8/h6f4/h6h4/h6c1/h6e3) at every depth from 1
    // through 12 -- the blunder was never reproduced below the real game's reported
    // depth 13, under either evaluator. This points at a depth-13-specific search
    // anomaly (see docs/architecture/diagnostics/B1-queen-safety-blunder.md), not an
    // NNUE evaluator weakness -- both evaluators show identical behavior at every depth
    // this test can practically exercise.
    //
    // This gate is a regression floor, not a fix verification: depth 13 itself is too
    // expensive to run in this suite, so this locks in the known-good shallow-depth
    // behavior. If this test ever starts failing, the blunder has regressed to a
    // cheaply-reproducible shallow depth and needs immediate attention.
    static final String B1_FEN =
            "1rb1kq1r/2p4p/ppn1pnpQ/3p1p2/3P4/P1P2NPP/1P2PP2/RN2KB1R w KQk - 1 10";

    @Test
    @Tag("regression")
    void queenSafetyRegression_B1() {
        Board board = new Board(B1_FEN);
        SearchResult result = new Searcher().searchDepth(board, DEFAULT_DEPTH);
        Move bestMove = result.bestMove();
        assertNotNull(bestMove, "Engine returned no move for B1_FEN");
        assertTrue(toUci(bestMove).startsWith("h6"),
                "Piece-safety regression (B1, 2026-07-15 SPRT game): the queen on h6 is "
                + "undefended and directly attacked by Black's queen on f8 -- engine must "
                + "move it. Got: " + toUci(bestMove) + " (the real game blundered here with "
                + "Nbd2, losing the queen to Qxh6)");
    }

    // ── Helper ──────────────────────────────────────────────────────

    private static String toUci(Move move) {
        int startFile = move.startSquare % 8;
        int startRank = 8 - (move.startSquare / 8);
        int targetFile = move.targetSquare % 8;
        int targetRank = 8 - (move.targetSquare / 8);
        String uci = "" + (char) ('a' + startFile) + startRank
                + (char) ('a' + targetFile) + targetRank;
        if ("promote-q".equals(move.reaction)) uci += "q";
        else if ("promote-r".equals(move.reaction)) uci += "r";
        else if ("promote-b".equals(move.reaction)) uci += "b";
        else if ("promote-n".equals(move.reaction)) uci += "n";
        return uci;
    }
}
