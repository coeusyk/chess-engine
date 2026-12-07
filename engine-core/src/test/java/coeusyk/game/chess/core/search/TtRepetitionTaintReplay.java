package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.notation.SanConverter;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfSystemProperty;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

import static coeusyk.game.chess.core.search.TtRepetitionHistoryReuseCharacterizationTest.START;
import static coeusyk.game.chess.core.search.TtRepetitionHistoryReuseCharacterizationTest.legal;
import static coeusyk.game.chess.core.search.TtRepetitionHistoryReuseCharacterizationTest.pgnMoves;

/**
 * Issue #287 step 5 driver (Invariant initiative #399): how often does refusing repetition-tainted table entries
 * change a move or the score, over the history-bearing positions of the archived manual games.
 *
 * <p>Two arms per game, each with its own table kept across the game's selected positions in order, as in play
 * (generation advanced before every search, table cleared at the start of each game):
 * <ul>
 *   <li>KEPT: {@link Searcher#REP_TAINT_TRACK}, the table is used as shipped and the taint is only counted.</li>
 *   <li>REFUSE: {@link Searcher#REP_TAINT_REFUSE}, an entry whose subtree met a repetition draw gives no score.</li>
 * </ul>
 * A history-bearing position is one after a halfmove clock of at least 4 (a four-ply cycle can exist), the same
 * selection as the #287 scan. Each searched position prints one TSV line, and each game and the run print a summary.
 * Both arms search the same fixed depth with the same default Searcher settings (classical evaluator, contempt 0,
 * the default searcher flags), so a difference can only come from refusing tainted entries.
 *
 * <p>Columns: see {@link #HEADER}. The REFUSE counters are the refusals. {@code cumRefused} is the number of tainted
 * hits the REFUSE arm has refused in this game so far, this search included. While it is 0 the two tables are
 * identical, so a difference on such a row is not a repetition effect and is printed as WARN (it would mean the two
 * arms are not deterministic). After the first refusal the tables diverge, which is the effect under test, so
 * later rows compare diverged tables; {@code refusedCutoffs} on the row itself says whether this search lost any
 * score cutoff to the refusal.
 *
 * <p>Off by default. Run with {@code -Dvex.ttRepReplay=true -Dtest=TtRepetitionTaintReplay} and the environment
 * variables {@code VEX_TT_REP_REPLAY_DEPTH} (default 8), {@code VEX_TT_REP_REPLAY_HASH_MB} (default 16),
 * {@code VEX_TT_REP_REPLAY_MAX_POSITIONS} (stop after this many searched positions, default no limit) and
 * {@code VEX_TT_REP_REPLAY_ONLY} (comma separated {@code game:ply} pairs such as {@code 2500_black:124}; default
 * every history-bearing position). The positions per game are always counted and printed before any search.
 */
class TtRepetitionTaintReplay {

    static final String HEADER = String.join("\t", "game", "ply", "depth", "occ", "moveKept", "moveRefuse",
            "scoreKept", "scoreRefuse", "swing", "moveChanged", "swingOver50", "nodesKept", "nodesRefuse",
            "msKept", "msRefuse", "keptTaintedStores", "keptTaintedHits", "keptTaintedHitsDiffCtx",
            "keptTaintedCutoffs", "keptTaintedCutoffsDiffCtx", "refusedHits", "refusedCutoffs",
            "refusedCutoffsDiffCtx", "cumRefused", "bothMate");

    private static final int SWING_CP = 50;
    private static final int MATE_RANGE = Searcher.MATE_SCORE - Searcher.MAX_PLY;

    @Test
    @EnabledIfSystemProperty(named = "vex.ttRepReplay", matches = "true")
    void replayArchivedGames() throws Exception {
        int depth = Integer.parseInt(System.getenv().getOrDefault("VEX_TT_REP_REPLAY_DEPTH", "8"));
        int hashMb = Integer.parseInt(System.getenv().getOrDefault("VEX_TT_REP_REPLAY_HASH_MB", "16"));
        int maxPositions = Integer.parseInt(System.getenv().getOrDefault("VEX_TT_REP_REPLAY_MAX_POSITIONS",
                String.valueOf(Integer.MAX_VALUE)));
        String only = System.getenv().getOrDefault("VEX_TT_REP_REPLAY_ONLY", "");
        Set<String> onlySet = only.isBlank() ? Set.of() : Set.of(only.split(","));

        Path games = Path.of("../docs/engineering/investigations/2026-11-27-manual-games/games");
        List<Path> files = new ArrayList<>();
        try (var stream = Files.newDirectoryStream(games, "*.pgn")) {
            stream.forEach(files::add);
        }
        files.sort(null);

        // Selection first, so the count of history-bearing positions is known before the first search.
        List<String> names = new ArrayList<>();
        List<List<String>> movesOf = new ArrayList<>();
        List<List<Integer>> plies = new ArrayList<>();
        int selectedTotal = 0;
        for (Path file : files) {
            String name = file.getFileName().toString().replaceFirst("\\.pgn$", "");
            List<String> moves = pgnMoves(file);
            List<Integer> selected = new ArrayList<>();
            Board running = new Board();
            for (int ply = 1; ply <= moves.size(); ply++) {
                running.makeMove(legal(running, moves.get(ply - 1)));
                if (running.getHalfmoveClock() < 4 || running.isCheckmate()) {
                    continue;
                }
                if (!onlySet.isEmpty() && !onlySet.contains(name + ":" + ply)) {
                    continue;
                }
                selected.add(ply);
            }
            names.add(name);
            movesOf.add(moves);
            plies.add(selected);
            selectedTotal += selected.size();
            System.out.println("TT-REP-REPLAY selected game " + name + " positions " + selected.size());
        }
        System.out.println("TT-REP-REPLAY selected total " + selectedTotal + " depth " + depth + " hashMb " + hashMb
                + " maxPositions " + maxPositions);
        System.out.println("TT-REP-REPLAY\t" + HEADER);

        long searched = 0;
        long moveChanges = 0;
        long swings = 0;
        long refusedRows = 0;
        long taintedHitRows = 0;
        long warnings = 0;
        long keptNanos = 0;
        long refuseNanos = 0;
        long[] keptTotals = new long[5];
        long[] refuseTotals = new long[5];
        for (int g = 0; g < names.size() && searched < maxPositions; g++) {
            if (plies.get(g).isEmpty()) {
                continue;
            }
            Searcher kept = new Searcher();
            Searcher refuse = new Searcher();
            // A fresh table per game stands in for ucinewgame. The mode is set after the table, which then
            // allocates the table's taint side array.
            TranspositionTable keptTable = new TranspositionTable(hashMb);
            TranspositionTable refuseTable = new TranspositionTable(hashMb);
            kept.setSharedTranspositionTable(keptTable);
            refuse.setSharedTranspositionTable(refuseTable);
            kept.setRepetitionTaintMode(Searcher.REP_TAINT_TRACK);
            refuse.setRepetitionTaintMode(Searcher.REP_TAINT_REFUSE);

            long cumRefused = 0;
            for (int ply : plies.get(g)) {
                if (searched >= maxPositions) {
                    break;
                }
                List<String> prefix = movesOf.get(g).subList(0, ply);
                Board keptBoard = TtRepetitionHistoryReuseCharacterizationTest.withHistory(START, prefix);
                Board refuseBoard = TtRepetitionHistoryReuseCharacterizationTest.withHistory(START, prefix);
                keptBoard.setSearchMode(true);
                refuseBoard.setSearchMode(true);
                int occ = keptBoard.reversibleOccurrenceCount();

                kept.resetRepetitionTaintCounters();
                refuse.resetRepetitionTaintCounters();
                keptTable.incrementGeneration();
                refuseTable.incrementGeneration();

                long t0 = System.nanoTime();
                SearchResult a = kept.searchDepth(keptBoard, depth);
                long t1 = System.nanoTime();
                SearchResult b = refuse.searchDepth(refuseBoard, depth);
                long t2 = System.nanoTime();
                keptNanos += t1 - t0;
                refuseNanos += t2 - t1;

                long[] ka = kept.getRepetitionTaintCounters();
                long[] rb = refuse.getRepetitionTaintCounters();
                for (int i = 0; i < 5; i++) {
                    keptTotals[i] += ka[i];
                    refuseTotals[i] += rb[i];
                }
                cumRefused += rb[1];

                String moveA = a.bestMove() == null ? "none" : SanConverter.toUci(a.bestMove());
                String moveB = b.bestMove() == null ? "none" : SanConverter.toUci(b.bestMove());
                boolean bothMate = Math.abs(a.scoreCp()) >= MATE_RANGE && Math.abs(b.scoreCp()) >= MATE_RANGE;
                int swing = Math.abs(a.scoreCp() - b.scoreCp());
                boolean moveChanged = !moveA.equals(moveB);
                boolean swingOver = !bothMate && swing > SWING_CP;
                searched++;
                if (moveChanged) {
                    moveChanges++;
                }
                if (swingOver) {
                    swings++;
                }
                if (rb[3] > 0) {
                    refusedRows++;
                }
                if (ka[1] > 0) {
                    taintedHitRows++;
                }
                if (cumRefused == 0 && (moveChanged || a.scoreCp() != b.scoreCp() || a.nodesVisited() != b.nodesVisited())) {
                    warnings++;
                    System.out.println("TT-REP-REPLAY WARN " + names.get(g) + " ply " + ply
                            + " differs while no tainted hit was refused yet");
                }
                System.out.println("TT-REP-REPLAY\t" + names.get(g) + "\t" + ply + "\t" + depth + "\t" + occ
                        + "\t" + moveA + "\t" + moveB + "\t" + a.scoreCp() + "\t" + b.scoreCp() + "\t" + swing
                        + "\t" + moveChanged + "\t" + swingOver + "\t" + a.nodesVisited() + "\t" + b.nodesVisited()
                        + "\t" + (t1 - t0) / 1_000_000 + "\t" + (t2 - t1) / 1_000_000
                        + "\t" + ka[0] + "\t" + ka[1] + "\t" + ka[2] + "\t" + ka[3] + "\t" + ka[4]
                        + "\t" + rb[1] + "\t" + rb[3] + "\t" + rb[4] + "\t" + cumRefused + "\t" + bothMate);
            }
        }
        System.out.println("TT-REP-REPLAY SUMMARY searched " + searched + " of " + selectedTotal + " depth " + depth
                + " moveChanges " + moveChanges + " swingsOver" + SWING_CP + " " + swings
                + " rowsWithKeptTaintedHit " + taintedHitRows + " rowsWithRefusedCutoff " + refusedRows
                + " warnings " + warnings);
        System.out.println("TT-REP-REPLAY SUMMARY kept taintedStores " + keptTotals[0] + " taintedHits " + keptTotals[1]
                + " diffCtxHits " + keptTotals[2] + " taintedCutoffs " + keptTotals[3] + " diffCtxCutoffs "
                + keptTotals[4]);
        System.out.println("TT-REP-REPLAY SUMMARY refuse taintedStores " + refuseTotals[0] + " refusedHits "
                + refuseTotals[1] + " diffCtxHits " + refuseTotals[2] + " refusedCutoffs " + refuseTotals[3]
                + " diffCtxCutoffs " + refuseTotals[4]);
        System.out.println("TT-REP-REPLAY SUMMARY cpuSeconds kept " + keptNanos / 1_000_000_000.0 + " refuse "
                + refuseNanos / 1_000_000_000.0 + " perPositionBothArms "
                + (searched == 0 ? 0 : (keptNanos + refuseNanos) / 1_000_000_000.0 / searched));
    }
}
