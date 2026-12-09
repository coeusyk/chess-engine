package coeusyk.game.chess.tuner;

import coeusyk.game.chess.core.eval.Evaluator;
import coeusyk.game.chess.core.models.Board;
import coeusyk.game.chess.core.models.Piece;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.IntStream;

/**
 * Candidate selection for a Texel run (#411). The optimizer records checkpoints at iteration boundaries fixed in advance,
 * and the candidate with the lowest production evaluator MSE on a held-out selection set is chosen, with the final iterate
 * reported beside it.
 *
 * <p>The selection set is carved from the train partition by game, so no game has positions on both sides of the cut. The
 * validation partition stays with K calibration and the test partition is never passed in here, so nothing in this class
 * can read it. A run is refused unless {@link #parity} shows that the tuner's integer static evaluator equals the production
 * {@link Evaluator} exactly on the selection set at the production parameters. Every candidate is then scored by the
 * production evaluator with the candidate loaded ({@link #productionMse}), and the tuner's static score is reported beside it.
 */
final class SelectionProtocol {

    /** Iteration boundaries recorded by default, chosen before any run. Iteration 0 (the start) is always a candidate. */
    static final int[] DEFAULT_CHECKPOINTS = {5, 10, 25, 50, 100, 200, 400};
    static final int DEFAULT_SELECTION_PERCENT = 10;
    static final long DEFAULT_SELECTION_SEED = 411L;

    private SelectionProtocol() {}

    // -----------------------------------------------------------------------
    // Provenance and the carve by game
    // -----------------------------------------------------------------------

    /**
     * Reads the per-position provenance of a corpus build (one JSON object per line with {@code fen4} and {@code game_uids})
     * into position key to game uids. Only those two fields are read, so the file is streamed without a JSON library.
     */
    static Map<String, String[]> loadProvenance(Path jsonl) throws IOException {
        Map<String, String[]> out = new HashMap<>();
        try (BufferedReader reader = Files.newBufferedReader(jsonl, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) continue;
                String fen4 = stringField(line, "\"fen4\": \"");
                String[] uids = arrayField(line, "\"game_uids\": [");
                if (fen4 == null || uids == null) {
                    throw new IllegalArgumentException("provenance line without fen4 or game_uids: "
                            + line.substring(0, Math.min(80, line.length())));
                }
                // A key that occurs on more than one line keeps the union of its games, never the last line only.
                out.merge(PositionLoader.positionKey(fen4), uids, (old, added) -> {
                    java.util.LinkedHashSet<String> union = new java.util.LinkedHashSet<>(Arrays.asList(old));
                    union.addAll(Arrays.asList(added));
                    return union.toArray(new String[0]);
                });
            }
        }
        return out;
    }

    private static String stringField(String line, String marker) {
        int at = line.indexOf(marker);
        if (at < 0) return null;
        int start = at + marker.length();
        int end = line.indexOf('"', start);
        return end < 0 ? null : line.substring(start, end);
    }

    private static String[] arrayField(String line, String marker) {
        int at = line.indexOf(marker);
        if (at < 0) return null;
        int start = at + marker.length();
        int end = line.indexOf(']', start);
        if (end < 0) return null;
        String body = line.substring(start, end).strip();
        if (body.isEmpty()) return new String[0];
        String[] parts = body.split(",");
        for (int i = 0; i < parts.length; i++) parts[i] = parts[i].strip().replace("\"", "");
        return parts;
    }

    /**
     * A game is a selection game when the first 8 bytes of SHA-256("{seed}:{uid}"), read as an unsigned big-endian number,
     * leave a remainder below {@code percent} modulo 100. The rule is stated in the manifest so it can be reproduced outside Java.
     */
    static boolean isSelectionGame(String uid, long seed, int percent) {
        try {
            byte[] d = MessageDigest.getInstance("SHA-256").digest((seed + ":" + uid).getBytes(StandardCharsets.UTF_8));
            long v = 0;
            for (int i = 0; i < 8; i++) v = (v << 8) | (d[i] & 0xffL);
            return Long.remainderUnsigned(v, 100) < percent;
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** What the cut did, written next to the run so the selection set can be rebuilt and checked. */
    record Manifest(long seed, int percent, int trainIn, int fitPositions, int selectionPositions, int droppedMixed,
                    int droppedNoProvenance, int selectionGames, int fitGames, String selectionSha256) {
        String toText() {
            return String.format(Locale.ROOT,
                    "rule=a game is a selection game when the first 8 bytes of SHA-256(\"<seed>:<game uid>\") read as an unsigned big-endian number, modulo 100, are below <percent>%n"
                    + "rule_positions=a train position goes to the selection set when every game it occurs in is a selection game, to the fit set when none is, and is dropped otherwise%n"
                    + "seed=%d%npercent=%d%ntrain_positions_in=%d%nfit_positions=%d%nselection_positions=%d%n"
                    + "dropped_mixed_games=%d%ndropped_no_provenance=%d%nselection_games=%d%nfit_games=%d%n"
                    + "selection_sha256=%s%n",
                    seed, percent, trainIn, fitPositions, selectionPositions, droppedMixed, droppedNoProvenance,
                    selectionGames, fitGames, selectionSha256);
        }
    }

    record Carve(List<LabelledPosition> fit, List<LabelledPosition> selection, Manifest manifest) {}

    /**
     * Splits {@code train} into the fit set and the selection set by game. A position that occurs in games of both kinds is
     * dropped from both, and so is a position the provenance does not know, so no game can contribute to both sides.
     */
    static Carve carve(List<LabelledPosition> train, Map<String, String[]> gamesByPosition, long seed, int percent) {
        if (percent <= 0 || percent >= 50) {
            throw new IllegalArgumentException("the selection percent must be in 1..49, got " + percent);
        }
        List<LabelledPosition> fit = new ArrayList<>();
        List<LabelledPosition> selection = new ArrayList<>();
        Set<String> selectionGames = new HashSet<>();
        Set<String> fitGames = new HashSet<>();
        TreeSet<String> selectionKeys = new TreeSet<>();
        int mixed = 0, unknown = 0;
        Map<String, Boolean> verdicts = new HashMap<>();
        for (LabelledPosition lp : train) {
            String key = PositionLoader.positionKey(lp.pos().fen());
            String[] uids = gamesByPosition.get(key);
            if (uids == null || uids.length == 0) { unknown++; continue; }
            int chosen = 0;
            for (String uid : uids) {
                if (verdicts.computeIfAbsent(uid, u -> isSelectionGame(u, seed, percent))) chosen++;
            }
            if (chosen == uids.length) {
                selection.add(lp);
                selectionKeys.add(key);
                selectionGames.addAll(Arrays.asList(uids));
            } else if (chosen == 0) {
                fit.add(lp);
                fitGames.addAll(Arrays.asList(uids));
            } else {
                mixed++;
            }
        }
        if (!java.util.Collections.disjoint(selectionGames, fitGames)) {
            throw new IllegalStateException("a game landed on both sides of the cut");
        }
        Manifest manifest = new Manifest(seed, percent, train.size(), fit.size(), selection.size(), mixed, unknown,
                selectionGames.size(), fitGames.size(), sha256(String.join("\n", selectionKeys)));
        return new Carve(java.util.Collections.unmodifiableList(fit), java.util.Collections.unmodifiableList(selection), manifest);
    }

    static String sha256(String text) {
        try {
            byte[] d = MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(64);
            for (byte b : d) sb.append(String.format("%02x", b));
            return sb.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    // -----------------------------------------------------------------------
    // Parity of the integer static evaluator with the production evaluator
    // -----------------------------------------------------------------------

    record Difference(String fen, int production, int tuner) {}

    record Parity(int compared, int differing, int maxAbsDifference, List<Difference> first) {
        boolean exact() { return differing == 0; }

        String toText() {
            StringBuilder sb = new StringBuilder(String.format(Locale.ROOT,
                    "positions_compared=%d%npositions_differing=%d%nmax_abs_difference_cp=%d%n", compared, differing, maxAbsDifference));
            for (Difference d : first) sb.append(String.format(Locale.ROOT, "first_difference=production %d tuner %d %s%n", d.production(), d.tuner(), d.fen()));
            return sb.toString();
        }
    }

    /**
     * Compares the production evaluator and the tuner's integer evaluator on every position, both as White-relative integer
     * centipawns, with the tuner running on {@code params} (the parameters of the production build when the gate is checked).
     */
    static Parity parity(List<LabelledPosition> positions, double[] params, int keepFirst) {
        final int n = positions.size();
        int[] production = new int[n];
        int[] tuner = new int[n];
        ThreadLocal<Evaluator> evaluators = ThreadLocal.withInitial(Evaluator::new);
        IntStream.range(0, n).parallel().forEach(i -> {
            Board board = new Board(positions.get(i).pos().fen());
            int stm = evaluators.get().evaluate(board);
            production[i] = Piece.isWhite(board.getActiveColor()) ? stm : -stm;
            tuner[i] = TunerEvaluator.evaluateStatic(board, params);
        });
        int differing = 0, max = 0;
        List<Difference> first = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            if (production[i] == tuner[i]) continue;
            differing++;
            max = Math.max(max, Math.abs(production[i] - tuner[i]));
            if (first.size() < keepFirst) first.add(new Difference(positions.get(i).pos().fen(), production[i], tuner[i]));
        }
        return new Parity(n, differing, max, first);
    }

    // -----------------------------------------------------------------------
    // Setup of a selection run: options, overlap with the validation corpus, parity
    // -----------------------------------------------------------------------

    /** The run was refused and nothing was selected. {@code exitCode} is the process exit status of {@link TunerMain}. */
    static final class SelectionRefused extends Exception {
        static final int PARITY = 3;
        static final int OVERLAP = 4;
        final int exitCode;

        SelectionRefused(int exitCode, String message) {
            super(message);
            this.exitCode = exitCode;
        }
    }

    /**
     * Selection needs a validation corpus of its own (K is calibrated on it, never on the fit or the selection set), and the
     * augmented or balanced inputs add positions that the carve by game cannot place, so both are refused.
     */
    static void checkOptions(Path provenance, Path validationCorpus, Path augment, boolean balanced) {
        if (provenance == null) return;
        if (validationCorpus == null) {
            throw new IllegalArgumentException("--selection-provenance needs --validation-corpus: K is calibrated on the "
                    + "validation corpus only, and without one the validation positions would be a slice of the fit corpus");
        }
        if (augment != null) {
            throw new IllegalArgumentException("--augment-corpus cannot be combined with --selection-provenance: its positions "
                    + "have no provenance and would be dropped silently");
        }
        if (balanced) {
            throw new IllegalArgumentException("--balanced-corpus cannot be combined with --selection-provenance: its generated "
                    + "colour twins have no provenance and would be dropped silently");
        }
    }

    /** Positions of the validation corpus that are also in the fit set or the selection set, by the corpus position key and by its colour twin. */
    record Overlap(int exactFit, int exactSelection, int twinFit, int twinSelection) {
        boolean any() { return exactFit + exactSelection > 0; }

        String toText() {
            return String.format(Locale.ROOT, "validation_overlap_fit_exact=%d%nvalidation_overlap_selection_exact=%d%n"
                    + "validation_overlap_fit_colour_twin=%d%nvalidation_overlap_selection_colour_twin=%d%n",
                    exactFit, exactSelection, twinFit, twinSelection);
        }
    }

    static Overlap validationOverlap(List<LabelledPosition> validation, List<LabelledPosition> fit, List<LabelledPosition> selection) {
        Set<String> keys = new HashSet<>();
        Set<String> twins = new HashSet<>();
        for (LabelledPosition lp : validation) {
            String fen = lp.pos().fen();
            keys.add(PositionLoader.positionKey(fen));
            String flipped = PositionLoader.colorFlipFen(fen);
            if (flipped != null) twins.add(PositionLoader.positionKey(flipped));
        }
        int[] fitCounts = count(fit, keys, twins);
        int[] selectionCounts = count(selection, keys, twins);
        return new Overlap(fitCounts[0], selectionCounts[0], fitCounts[1], selectionCounts[1]);
    }

    private static int[] count(List<LabelledPosition> side, Set<String> keys, Set<String> twins) {
        int exact = 0, twin = 0;
        for (LabelledPosition lp : side) {
            String key = PositionLoader.positionKey(lp.pos().fen());
            if (keys.contains(key)) exact++;
            if (twins.contains(key)) twin++;
        }
        return new int[]{exact, twin};
    }

    record Prepared(Carve carve, Parity parity, Overlap overlap) {}

    /**
     * Carves the selection set, refuses any position shared with the validation corpus, and requires exact parity of the integer
     * static evaluator with the production evaluator on the selection set at {@code productionParams}. The manifest, the overlap
     * and the parity report are written to {@code outDir} before a refusal is thrown, so a refused run leaves its evidence.
     */
    static Prepared prepare(List<LabelledPosition> train, List<LabelledPosition> validation, Map<String, String[]> provenance,
                            long seed, int percent, double[] productionParams, Path outDir, String manifestExtra)
            throws IOException, SelectionRefused {
        Carve carve = carve(train, provenance, seed, percent);
        Files.createDirectories(outDir);
        Overlap overlap = validationOverlap(validation, carve.fit(), carve.selection());
        Files.writeString(outDir.resolve("selection-manifest.txt"), carve.manifest().toText() + manifestExtra + overlap.toText());
        if (overlap.any()) {
            throw new SelectionRefused(SelectionRefused.OVERLAP, "the validation corpus shares positions with the carved sets (fit "
                    + overlap.exactFit() + ", selection " + overlap.exactSelection() + "): K would be calibrated on positions that are fitted or selected on");
        }
        Parity parity = parity(carve.selection(), productionParams, 20);
        Files.writeString(outDir.resolve("selection-parity.txt"), parity.toText());
        if (!parity.exact()) {
            throw new SelectionRefused(SelectionRefused.PARITY, "the integer static evaluator differs from the production evaluator on "
                    + parity.differing() + " selection positions (first: "
                    + (parity.first().isEmpty() ? "none" : parity.first().get(0).fen()) + "). No selection is made.");
        }
        return new Prepared(carve, parity, overlap);
    }

    // -----------------------------------------------------------------------
    // Selection among checkpoints
    // -----------------------------------------------------------------------

    /**
     * One candidate with both of its scores on the selection set: {@code productionMse}, the production evaluator with the
     * candidate loaded (the score the selection ranks on), and {@code tunerMse}, the tuner's integer static evaluator (reported
     * beside it). The two differ only through the mop-up term, which the objective holds at the production material values.
     */
    record Candidate(String label, int iteration, double[] rounded, double tunerMse, double productionMse) {}

    /** The production evaluator's MSE on the selection set for one rounded candidate; {@link #productionMse} in a run. */
    @FunctionalInterface
    interface ProductionScorer {
        double score(double[] rounded) throws IOException;
    }

    record Selection(List<Candidate> candidates, Candidate selected, Candidate finalIterate, double k, List<Integer> notReached) {
        String toText() {
            StringBuilder sb = new StringBuilder(String.format(Locale.ROOT,
                    "k=%.6f%nk_basis=the K of the starting (production) parameters before tuning, calibrated on the validation corpus unless --k was given, and used for every candidate%n"
                    + "selection_metric=production evaluator MSE on the selection set with all 832 parameters of the candidate loaded; the tuner's integer static MSE is reported beside it%n", k));
            for (Candidate c : candidates) {
                sb.append(String.format(Locale.ROOT, "candidate=%s iteration=%d production_mse=%.8f tuner_mse=%.8f production_minus_tuner=%.3e%n",
                        c.label(), c.iteration(), c.productionMse(), c.tunerMse(), c.productionMse() - c.tunerMse()));
            }
            for (int iteration : notReached) {
                sb.append(String.format(Locale.ROOT, "candidate=checkpoint-%d iteration=%d not reached (the optimizer stopped first, no score)%n", iteration, iteration));
            }
            sb.append(String.format(Locale.ROOT, "selected=%s production_mse=%.8f tuner_mse=%.8f%nfinal_iterate production_mse=%.8f tuner_mse=%.8f%n",
                    selected.label(), selected.productionMse(), selected.tunerMse(), finalIterate.productionMse(), finalIterate.tunerMse()));
            return sb.toString();
        }
    }

    /**
     * Scores the start, every recorded checkpoint and the final iterate on the selection set at one common K, and selects the
     * lowest production evaluator MSE ({@code production}). A tie goes to the earlier iteration. Every tuner-side score is
     * computed before the first production score, because {@link #productionMse} loads each candidate into the production
     * evaluator and the tuner reads some production constants. Only the selection set is passed in, so neither the validation
     * nor the test partition can influence the choice.
     */
    static Selection select(double[] start, Map<Integer, TunerRunMetrics.Checkpoint> checkpoints, java.util.Set<Integer> registered,
                            double[] finalIterate, int finalIteration, List<LabelledPosition> selectionSet, double k,
                            ProductionScorer production) throws IOException {
        List<String> labels = new ArrayList<>();
        List<Integer> iterations = new ArrayList<>();
        List<double[]> rounded = new ArrayList<>();
        labels.add("start");
        iterations.add(0);
        rounded.add(EvalParams.roundToIntegers(start));
        for (TunerRunMetrics.Checkpoint cp : checkpoints.values()) {
            labels.add("checkpoint-" + cp.iteration());
            iterations.add(cp.iteration());
            rounded.add(EvalParams.roundToIntegers(cp.params()));
        }
        labels.add("final");
        iterations.add(finalIteration);
        rounded.add(EvalParams.roundToIntegers(finalIterate));

        double[] tuner = new double[rounded.size()];
        for (int i = 0; i < tuner.length; i++) tuner[i] = TunerEvaluator.computeStaticMse(selectionSet, rounded.get(i), k);
        List<Candidate> all = new ArrayList<>();
        for (int i = 0; i < tuner.length; i++) {
            all.add(new Candidate(labels.get(i), iterations.get(i), rounded.get(i), tuner[i], production.score(rounded.get(i))));
        }
        Candidate best = all.get(0);
        for (Candidate c : all) {
            if (c.productionMse() < best.productionMse() - 1e-15) best = c;
        }
        List<Integer> notReached = new ArrayList<>();
        for (int iteration : new TreeSet<>(registered)) {
            if (!checkpoints.containsKey(iteration)) notReached.add(iteration);
        }
        return new Selection(all, best, all.get(all.size() - 1), k, notReached);
    }

    // -----------------------------------------------------------------------
    // Re-scoring with the production evaluator, in process
    // -----------------------------------------------------------------------

    /** The production override key of a tuner parameter, or null when production has no override for it (tables, mobility, the EvalConfig terms). */
    static String overrideKey(int idx) {
        if (idx >= EvalParams.IDX_PASSED_MG_START && idx < EvalParams.IDX_PASSED_MG_START + 6) return "PASSED_MG_" + (idx - EvalParams.IDX_PASSED_MG_START + 1);
        if (idx >= EvalParams.IDX_PASSED_EG_START && idx < EvalParams.IDX_PASSED_EG_START + 6) return "PASSED_EG_" + (idx - EvalParams.IDX_PASSED_EG_START + 1);
        switch (idx) {
            case EvalParams.IDX_SHIELD_RANK2: return "SHIELD_RANK2";
            case EvalParams.IDX_SHIELD_RANK3: return "SHIELD_RANK3";
            case EvalParams.IDX_OPEN_FILE: return "OPEN_FILE_PENALTY";
            case EvalParams.IDX_HALF_OPEN_FILE: return "HALF_OPEN_FILE_PENALTY";
            case EvalParams.IDX_ATK_KNIGHT: return "ATK_WEIGHT_KNIGHT";
            case EvalParams.IDX_ATK_BISHOP: return "ATK_WEIGHT_BISHOP";
            case EvalParams.IDX_ATK_ROOK: return "ATK_WEIGHT_ROOK";
            case EvalParams.IDX_ATK_QUEEN: return "ATK_WEIGHT_QUEEN";
            case EvalParams.IDX_TEMPO: return "TEMPO";
            case EvalParams.IDX_HANGING_PENALTY: return "HANGING_PENALTY";
            case EvalParams.IDX_KING_SAFETY_SCALE: return "KING_SAFETY_SCALE";
            case EvalParams.IDX_PIECE_ATK_BY_PAWN_MG: return "PIECE_ATTACKED_BY_PAWN_MG";
            case EvalParams.IDX_ISOLATED_MG: return "ISOLATED_MG";
            case EvalParams.IDX_ISOLATED_EG: return "ISOLATED_EG";
            case EvalParams.IDX_DOUBLED_MG: return "DOUBLED_MG";
            case EvalParams.IDX_DOUBLED_EG: return "DOUBLED_EG";
            default: return null;
        }
    }

    /** The override file content of every parameter that has a production key, with the values of {@code params}. */
    private static Map<String, Integer> keyed(double[] params) {
        Map<String, Integer> out = new LinkedHashMap<>();
        for (int i = 0; i < params.length; i++) {
            String key = overrideKey(i);
            if (key != null) out.put(key, (int) params[i]);
        }
        return out;
    }

    /** The production evaluator's live tables in the tuner's order: PST (MG then EG per piece type, pawn to king), material, mobility. */
    private static int[][] liveTables() {
        String[] pieces = {"PAWN", "KNIGHT", "BISHOP", "ROOK", "QUEEN", "KING"};
        int[][] out = new int[16][];
        for (int i = 0; i < 6; i++) {
            out[2 * i] = coreArray(coeusyk.game.chess.core.eval.PieceSquareTables.class, "MG_" + pieces[i]);
            out[2 * i + 1] = coreArray(coeusyk.game.chess.core.eval.PieceSquareTables.class, "EG_" + pieces[i]);
        }
        out[12] = coeusyk.game.chess.core.eval.PieceSquareTables.MG_MATERIAL;
        out[13] = coeusyk.game.chess.core.eval.PieceSquareTables.EG_MATERIAL;
        out[14] = coreArray(Evaluator.class, "MG_MOBILITY");
        out[15] = coreArray(Evaluator.class, "EG_MOBILITY");
        return out;
    }

    /** The contents of a package-private or private engine-core array, which stays in the table the evaluator reads. */
    private static int[] coreArray(Class<?> owner, String name) {
        try {
            java.lang.reflect.Field f = owner.getDeclaredField(name);
            f.setAccessible(true);
            return (int[]) f.get(null);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("production table " + owner.getSimpleName() + "." + name + " is not readable", e);
        }
    }

    private static void putTables(int[][] tables, double[] p) {
        for (int pt = 1; pt <= 6; pt++) {
            int base = EvalParams.IDX_PST_START + (pt - 1) * 128;
            for (int sq = 0; sq < 64; sq++) {
                tables[2 * (pt - 1)][sq] = (int) p[base + sq];
                tables[2 * (pt - 1) + 1][sq] = (int) p[base + 64 + sq];
            }
            tables[12][pt] = (int) p[2 * (pt - 1)];
            tables[13][pt] = (int) p[2 * (pt - 1) + 1];
        }
        for (int i = 0; i < 4; i++) {      // knight, bishop, rook, queen are piece types 2 to 5
            tables[14][2 + i] = (int) p[EvalParams.IDX_MOB_MG_START + i];
            tables[15][2 + i] = (int) p[EvalParams.IDX_MOB_EG_START + i];
        }
    }

    static coeusyk.game.chess.core.eval.EvalConfig configOf(double[] p) {
        return new coeusyk.game.chess.core.eval.EvalConfig(
                (int) p[EvalParams.IDX_BISHOP_PAIR_MG], (int) p[EvalParams.IDX_BISHOP_PAIR_EG],
                (int) p[EvalParams.IDX_ROOK_7TH_MG], (int) p[EvalParams.IDX_ROOK_7TH_EG],
                (int) p[EvalParams.IDX_ROOK_OPEN_FILE_MG], (int) p[EvalParams.IDX_ROOK_OPEN_FILE_EG],
                (int) p[EvalParams.IDX_ROOK_SEMI_OPEN_MG], (int) p[EvalParams.IDX_ROOK_SEMI_OPEN_EG],
                (int) p[EvalParams.IDX_KNIGHT_OUTPOST_MG], (int) p[EvalParams.IDX_KNIGHT_OUTPOST_EG],
                (int) p[EvalParams.IDX_CONNECTED_PAWN_MG], (int) p[EvalParams.IDX_CONNECTED_PAWN_EG],
                (int) p[EvalParams.IDX_BACKWARD_PAWN_MG], (int) p[EvalParams.IDX_BACKWARD_PAWN_EG],
                (int) p[EvalParams.IDX_ROOK_BEHIND_PASSER_MG], (int) p[EvalParams.IDX_ROOK_BEHIND_PASSER_EG]);
    }

    /**
     * The production evaluator's MSE with {@code candidate} loaded into it, for all 832 parameters. The parameters with a
     * production key (the scalars, the passed pawn bonuses and the four isolated and doubled pawn terms) go in through
     * {@code EvalParams.loadOverrides} of
     * engine-core, the way the engine applies {@code --param-overrides}; the material, piece-square and mobility tables are
     * written into the evaluator's own arrays; the bishop pair, rook, outpost and pawn terms are an {@code EvalConfig} for the
     * evaluator instances. The live values are snapshotted first and written back before returning, whatever happens, so the
     * process ends as it was and no engine default changes. Call it only after every tuner-side score is computed, since the
     * tuner reads some production constants.
     */
    static double productionMse(List<LabelledPosition> positions, double[] candidate, double k, Path scratch) throws IOException {
        return withCandidateLoaded(candidate, scratch,
                () -> TunerMain.computeProductionEvaluatorMse(positions, k, configOf(candidate)));
    }

    /**
     * Runs {@code body} with {@code candidate} loaded into the production evaluator and restores the live state afterwards,
     * whatever happens. {@link #productionMse} is this with the MSE as the body; the residual probe of the investigation notes
     * uses it to read single positions.
     */
    static <T> T withCandidateLoaded(double[] candidate, Path scratch, java.util.function.Supplier<T> body) throws IOException {
        // The restore values are a snapshot of the live production state taken here, before anything is applied, so the
        // process ends exactly as it was whatever state it was in.
        Map<String, Integer> restore = keyed(EvalParams.extractFromCurrentEval());
        int[][] tables = liveTables();
        int[][] saved = new int[tables.length][];
        for (int i = 0; i < tables.length; i++) saved[i] = tables[i].clone();
        Throwable failure = null;
        T result = null;
        try {
            coeusyk.game.chess.core.eval.EvalParams.loadOverrides(write(scratch.resolve("candidate-overrides.txt"), keyed(candidate)));
            putTables(tables, candidate);
            result = body.get();
        } catch (Throwable t) {
            failure = t;
        }
        for (int i = 0; i < tables.length; i++) System.arraycopy(saved[i], 0, tables[i], 0, saved[i].length);
        try {
            coeusyk.game.chess.core.eval.EvalParams.loadOverrides(write(scratch.resolve("restore-overrides.txt"), restore));
        } catch (Throwable t) {
            // A failed restore never hides the first failure: it is attached to it, or is the failure if there was none.
            if (failure == null) failure = t; else failure.addSuppressed(t);
        }
        if (failure == null) return result;
        if (failure instanceof IOException io) throw io;
        if (failure instanceof RuntimeException re) throw re;
        if (failure instanceof Error err) throw err;
        throw new IllegalStateException(failure);
    }

    static Path write(Path file, Map<String, Integer> values) throws IOException {
        StringBuilder sb = new StringBuilder();
        values.forEach((k, v) -> sb.append(k).append('=').append(v).append('\n'));
        Files.writeString(file, sb.toString());
        return file;
    }
}
