package coeusyk.game.chess.core.eval;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.IntConsumer;
import java.util.function.IntSupplier;

/**
 * Runtime-overrideable evaluation constants used by CLOP / parameter-search tuning.
 *
 * <p>All fields are {@code public static int} (not {@code final}) so that
 * {@link #loadOverrides(Path)} can update them before the engine enters its UCI loop.
 * They must be written <em>once</em>, at startup, before any search thread is spawned.
 * There is no CAS or lock: the contract is single-writer/multi-reader with a
 * happens-before established by the UCI main-thread initialization.
 *
 * <p>Default values match the hard-coded constants that previously lived in
 * {@link KingSafety} and {@link Evaluator}.
 *
 * <p>If {@link #loadOverrides(Path)} is never called the engine behaves identically
 * to the previous build.
 */
public final class EvalParams {

    // -----------------------------------------------------------------------
    // KingSafety constants
    // -----------------------------------------------------------------------

    /** Bonus per pawn on rank immediately in front of a castled king. */
    public static int SHIELD_RANK2 = 12;

    /** Bonus per pawn on the rank two steps in front of a castled king. */
    public static int SHIELD_RANK3 = 7;

    /** Penalty per open file adjacent to (or on) the king's file. */
    public static int OPEN_FILE_PENALTY = 45;

    /** Penalty per half-open file adjacent to (or on) the king's file. */
    public static int HALF_OPEN_FILE_PENALTY = 13;

    /**
     * Scale (in percent) applied to defender-side pawn-shield/open-file score when kings are
     * on opposite flanks. 100 = no discount, 75 = 0.75x.
     */
    public static int OPPOSITE_FLANK_SHIELD_SCALE = 75;

    /** Attacker-pressure weight for enemy knights near the king. */
    public static int ATK_WEIGHT_KNIGHT = 6;

    /** Attacker-pressure weight for enemy bishops near the king. */
    public static int ATK_WEIGHT_BISHOP = 2;

    /** Attacker-pressure weight for enemy rooks near the king. */
    public static int ATK_WEIGHT_ROOK = 12;

    /**
     * Attacker-pressure weight for enemy queens near the king. It was 0, so a queen aimed at the king zone
     * added no pressure; that value came from a game-based run whose result columns were later found swapped.
     * An offline residual study on data/quiet-labeled-augmented.epd (Texel MSE at K = 1.5, 776,000 positions)
     * lowers the MSE for every weight from 3 to 8, in both halves of the corpus and for both colours. 4 gives
     * about 70 percent of the gain at 6 and is the conservative pick.
     */
    public static int ATK_WEIGHT_QUEEN = 4;

    /**
     * Global percentage scale applied to the attacker-pressure king safety penalty
     * (i.e., the SAFETY_TABLE lookup result). 100 = current strength; larger values
     * increase the penalty proportionally. Tunable via the engine-tuner king-safety
     * group; runtime override via EvalParams override file.
     */
    public static int KING_SAFETY_SCALE = 100;

    // -----------------------------------------------------------------------
    // Evaluator constants
    // -----------------------------------------------------------------------

    /** Centipawn penalty applied per undefended attacked non-king piece. */
    public static int HANGING_PENALTY = 40;

    /**
     * MG-only penalty (centipawns, typically negative) per minor piece or rook that is
     * attacked by an enemy pawn and has at most one safe retreat square.  Applied to
     * mgScore before phase interpolation; tapers naturally to zero in the endgame.
     */
    public static int PIECE_ATTACKED_BY_PAWN_MG = -20;

    /**
     * Side-to-move bonus in centipawns (tempo).
     * 17 cp is historically reasonable (engines typically use 12–25 cp).
     */
    public static int TEMPO = 17;

    // -----------------------------------------------------------------------
    // Search constants (contempt) — tunable via CLOP override file
    // -----------------------------------------------------------------------

    /**
     * Minimum side-to-move MG material+PST advantage (centipawns) required for contempt
     * to activate.  Positions within ±CONTEMPT_THRESHOLD of equality always return a
     * neutral draw score (0) regardless of the contempt setting.
     */
    public static int CONTEMPT_THRESHOLD = 150;

    /**
     * Default draw-contempt penalty in centipawns.  Applied as a negative score to
     * repetition/50-move draws when the side to move holds an advantage exceeding
     * {@link #CONTEMPT_THRESHOLD}.  This is the default of a bare {@code Searcher}
     * ({@code Searcher.DEFAULT_CONTEMPT_CP}). The UCI {@code Contempt} option does not use it: the
     * UCI front end starts at 0 and passes its own value to every searcher (#278). A {@code CONTEMPT_VALUE}
     * override therefore has no effect on a UCI engine, which says so at startup.
     */
    public static int CONTEMPT_VALUE = 50;

    // -----------------------------------------------------------------------
    // Search constants of the pruning, reduction and extension group (#409)
    // -----------------------------------------------------------------------
    // Defaults are the constants Searcher has always used. A Searcher copies them into its own final fields when it is
    // constructed, so the search reads no static. Only constants that already had a name are listed here.

    /** Reverse futility pruning: deepest remaining depth at which it applies. */
    public static int RFP_MAX_DEPTH = 6;
    /** Reverse futility pruning: margin per remaining ply, centipawns. */
    public static int RFP_MARGIN = 80;
    /** Futility pruning margin with one ply left, centipawns. */
    public static int FUTILITY_MARGIN_DEPTH_1 = 150;
    /** Futility pruning margin with two plies left, centipawns. */
    public static int FUTILITY_MARGIN_DEPTH_2 = 300;
    /** Razoring margin with one ply left, centipawns. */
    public static int RAZOR_MARGIN_DEPTH_1 = 300;
    /** Razoring margin with two plies left, centipawns. */
    public static int RAZOR_MARGIN_DEPTH_2 = 600;
    /** Late move pruning: deepest remaining depth at which it applies. At most 3, the depth of the count table. */
    public static int LMP_MAX_DEPTH = 3;
    /** Late move pruning: quiet moves searched before the rest are skipped, at depth 1, 2 and 3, node not improving. */
    public static int LMP_COUNT_1 = 2;
    public static int LMP_COUNT_2 = 3;
    public static int LMP_COUNT_3 = 5;
    /** The same counts for a node that is improving. */
    public static int LMP_IMPROVING_COUNT_1 = 5;
    public static int LMP_IMPROVING_COUNT_2 = 7;
    public static int LMP_IMPROVING_COUNT_3 = 11;
    /** Null move pruning: shallowest remaining depth at which it applies (the search also needs depth 4 or more). */
    public static int NULL_MOVE_DEPTH_THRESHOLD = 4;
    /** Late move reduction divisor in hundredths: R = max(1, floor(1 + ln(depth) * ln(move) / (value / 100))). */
    public static int LMR_LOG_DIVISOR_X100 = 170;
    /** Aspiration window half width at the first attempt, centipawns. */
    public static int ASPIRATION_INITIAL_DELTA_CP = 25;
    /** Singular extension: shallowest remaining depth at which the verification search runs. */
    public static int SINGULAR_DEPTH_THRESHOLD = 8;
    /** Singular extension: verification margin per remaining ply, centipawns. */
    public static int SINGULAR_MARGIN_PER_PLY = 8;
    /** Singular extension: flat offset added to the verification margin, centipawns. */
    public static int SINGULAR_EXTENSION_MARGIN = -10;
    /** Quiescence delta pruning: safety margin, centipawns. */
    public static int DELTA_MARGIN = 200;
    /** Quiescence delta pruning is off when this many pieces or fewer remain on the board. */
    public static int DELTA_MIN_PIECE_COUNT = 6;

    // -----------------------------------------------------------------------
    // Pawn structure — passed pawn rank bonuses
    // -----------------------------------------------------------------------

    /**
     * Passed pawn MG bonus indexed 0..7 (rank index in direction of advancement).
     * Index 0 (start rank) and 7 (promotion rank) are pinned at 0; indices 1..6 are tunable.
     * Default values match the previously hardcoded {@code PawnStructure.PASSED_MG} array.
     */
    public static int[] PASSED_PAWN_RANK_BONUS_MG = {0, 8, 4, 0, 8, 10, 52, 0};

    /**
     * Passed pawn EG bonus indexed 0..7 (rank index in direction of advancement).
     * Index 0 (start rank) and 7 (promotion rank) are pinned at 0; indices 1..6 are tunable.
     * Default values match the previously hardcoded {@code PawnStructure.PASSED_EG} array.
     */
    public static int[] PASSED_PAWN_RANK_BONUS_EG = {0, 5, 11, 32, 59, 129, 129, 0};

    /** Penalty per isolated pawn, middlegame, centipawns. Was a compile-time constant of {@code PawnStructure} (#411). */
    public static int ISOLATED_MG = 14;
    /** Penalty per isolated pawn, endgame, centipawns. */
    public static int ISOLATED_EG = 7;
    /** Penalty per doubled pawn, middlegame, centipawns. Zero in production; a tuned value may be negative (a bonus). */
    public static int DOUBLED_MG = 0;
    /** Penalty per doubled pawn, endgame, centipawns. */
    public static int DOUBLED_EG = 13;

    // -----------------------------------------------------------------------

    private EvalParams() {}

    /**
     * One overridable parameter: its key, the inclusive range an override may take, and how to read and write it.
     * The range is a sanity bound that catches a sign, unit or typo mistake. It is not a tuning range.
     */
    public record Spec(String key, int min, int max, IntSupplier get, IntConsumer set) { }

    private static final int CP_MIN = -1000;
    private static final int CP_MAX = 1000;

    private static final List<Spec> SPECS = buildSpecs();

    private static List<Spec> buildSpecs() {
        List<Spec> s = new ArrayList<>();
        s.add(new Spec("SHIELD_RANK2", CP_MIN, CP_MAX, () -> SHIELD_RANK2, v -> SHIELD_RANK2 = v));
        s.add(new Spec("SHIELD_RANK3", CP_MIN, CP_MAX, () -> SHIELD_RANK3, v -> SHIELD_RANK3 = v));
        s.add(new Spec("OPEN_FILE_PENALTY", CP_MIN, CP_MAX, () -> OPEN_FILE_PENALTY, v -> OPEN_FILE_PENALTY = v));
        s.add(new Spec("HALF_OPEN_FILE_PENALTY", CP_MIN, CP_MAX, () -> HALF_OPEN_FILE_PENALTY, v -> HALF_OPEN_FILE_PENALTY = v));
        s.add(new Spec("OPPOSITE_FLANK_SHIELD_SCALE", 0, 100, () -> OPPOSITE_FLANK_SHIELD_SCALE, v -> OPPOSITE_FLANK_SHIELD_SCALE = v));
        s.add(new Spec("ATK_WEIGHT_KNIGHT", CP_MIN, CP_MAX, () -> ATK_WEIGHT_KNIGHT, v -> ATK_WEIGHT_KNIGHT = v));
        s.add(new Spec("ATK_WEIGHT_BISHOP", CP_MIN, CP_MAX, () -> ATK_WEIGHT_BISHOP, v -> ATK_WEIGHT_BISHOP = v));
        s.add(new Spec("ATK_WEIGHT_ROOK", CP_MIN, CP_MAX, () -> ATK_WEIGHT_ROOK, v -> ATK_WEIGHT_ROOK = v));
        s.add(new Spec("ATK_WEIGHT_QUEEN", CP_MIN, CP_MAX, () -> ATK_WEIGHT_QUEEN, v -> ATK_WEIGHT_QUEEN = v));
        s.add(new Spec("KING_SAFETY_SCALE", 0, 1000, () -> KING_SAFETY_SCALE, v -> KING_SAFETY_SCALE = v));
        s.add(new Spec("HANGING_PENALTY", CP_MIN, CP_MAX, () -> HANGING_PENALTY, v -> HANGING_PENALTY = v));
        s.add(new Spec("PIECE_ATTACKED_BY_PAWN_MG", CP_MIN, CP_MAX, () -> PIECE_ATTACKED_BY_PAWN_MG, v -> PIECE_ATTACKED_BY_PAWN_MG = v));
        s.add(new Spec("TEMPO", CP_MIN, CP_MAX, () -> TEMPO, v -> TEMPO = v));
        // The contempt range keeps -CONTEMPT_THRESHOLD from overflowing in Searcher.contemptScore().
        s.add(new Spec("CONTEMPT_THRESHOLD", 0, 32767, () -> CONTEMPT_THRESHOLD, v -> CONTEMPT_THRESHOLD = v));
        s.add(new Spec("CONTEMPT_VALUE", 0, 32767, () -> CONTEMPT_VALUE, v -> CONTEMPT_VALUE = v));
        for (int r = 1; r <= 6; r++) {
            final int rank = r;
            s.add(new Spec("PASSED_MG_" + r, CP_MIN, CP_MAX, () -> PASSED_PAWN_RANK_BONUS_MG[rank], v -> PASSED_PAWN_RANK_BONUS_MG[rank] = v));
        }
        for (int r = 1; r <= 6; r++) {
            final int rank = r;
            s.add(new Spec("PASSED_EG_" + r, CP_MIN, CP_MAX, () -> PASSED_PAWN_RANK_BONUS_EG[rank], v -> PASSED_PAWN_RANK_BONUS_EG[rank] = v));
        }
        s.add(new Spec("ISOLATED_MG", CP_MIN, CP_MAX, () -> ISOLATED_MG, v -> ISOLATED_MG = v));
        s.add(new Spec("ISOLATED_EG", CP_MIN, CP_MAX, () -> ISOLATED_EG, v -> ISOLATED_EG = v));
        s.add(new Spec("DOUBLED_MG", CP_MIN, CP_MAX, () -> DOUBLED_MG, v -> DOUBLED_MG = v));
        s.add(new Spec("DOUBLED_EG", CP_MIN, CP_MAX, () -> DOUBLED_EG, v -> DOUBLED_EG = v));
        return List.copyOf(s);
    }

    /** The overridable evaluation parameters (and the two contempt keys), in a fixed order. For tests and tools. */
    static List<Spec> specs() {
        return SPECS;
    }

    private static final List<Spec> SEARCH_SPECS = buildSearchSpecs();

    /**
     * The search constants of #409. The ranges are sanity bounds that protect the code (an array index, a divisor, a
     * depth gate), not tuning ranges. Each has the production value inside it.
     */
    private static List<Spec> buildSearchSpecs() {
        List<Spec> s = new ArrayList<>();
        s.add(new Spec("RFP_MAX_DEPTH", 0, 12, () -> RFP_MAX_DEPTH, v -> RFP_MAX_DEPTH = v));
        s.add(new Spec("RFP_MARGIN", 1, 500, () -> RFP_MARGIN, v -> RFP_MARGIN = v));
        s.add(new Spec("FUTILITY_MARGIN_DEPTH_1", 1, 1000, () -> FUTILITY_MARGIN_DEPTH_1, v -> FUTILITY_MARGIN_DEPTH_1 = v));
        s.add(new Spec("FUTILITY_MARGIN_DEPTH_2", 1, 2000, () -> FUTILITY_MARGIN_DEPTH_2, v -> FUTILITY_MARGIN_DEPTH_2 = v));
        s.add(new Spec("RAZOR_MARGIN_DEPTH_1", 1, 2000, () -> RAZOR_MARGIN_DEPTH_1, v -> RAZOR_MARGIN_DEPTH_1 = v));
        s.add(new Spec("RAZOR_MARGIN_DEPTH_2", 1, 3000, () -> RAZOR_MARGIN_DEPTH_2, v -> RAZOR_MARGIN_DEPTH_2 = v));
        // The count table has depths 1 to 3, so a larger depth would index past it.
        s.add(new Spec("LMP_MAX_DEPTH", 0, 3, () -> LMP_MAX_DEPTH, v -> LMP_MAX_DEPTH = v));
        s.add(new Spec("LMP_COUNT_1", 0, 64, () -> LMP_COUNT_1, v -> LMP_COUNT_1 = v));
        s.add(new Spec("LMP_COUNT_2", 0, 64, () -> LMP_COUNT_2, v -> LMP_COUNT_2 = v));
        s.add(new Spec("LMP_COUNT_3", 0, 64, () -> LMP_COUNT_3, v -> LMP_COUNT_3 = v));
        s.add(new Spec("LMP_IMPROVING_COUNT_1", 0, 64, () -> LMP_IMPROVING_COUNT_1, v -> LMP_IMPROVING_COUNT_1 = v));
        s.add(new Spec("LMP_IMPROVING_COUNT_2", 0, 64, () -> LMP_IMPROVING_COUNT_2, v -> LMP_IMPROVING_COUNT_2 = v));
        s.add(new Spec("LMP_IMPROVING_COUNT_3", 0, 64, () -> LMP_IMPROVING_COUNT_3, v -> LMP_IMPROVING_COUNT_3 = v));
        // Below 4 the gate depth - 3 > 0 of the null move test already decides, so lower values would be the same search.
        s.add(new Spec("NULL_MOVE_DEPTH_THRESHOLD", 4, 12, () -> NULL_MOVE_DEPTH_THRESHOLD, v -> NULL_MOVE_DEPTH_THRESHOLD = v));
        // The divisor must stay above zero.
        s.add(new Spec("LMR_LOG_DIVISOR_X100", 50, 400, () -> LMR_LOG_DIVISOR_X100, v -> LMR_LOG_DIVISOR_X100 = v));
        s.add(new Spec("ASPIRATION_INITIAL_DELTA_CP", 5, 200, () -> ASPIRATION_INITIAL_DELTA_CP, v -> ASPIRATION_INITIAL_DELTA_CP = v));
        s.add(new Spec("SINGULAR_DEPTH_THRESHOLD", 4, 16, () -> SINGULAR_DEPTH_THRESHOLD, v -> SINGULAR_DEPTH_THRESHOLD = v));
        s.add(new Spec("SINGULAR_MARGIN_PER_PLY", 0, 64, () -> SINGULAR_MARGIN_PER_PLY, v -> SINGULAR_MARGIN_PER_PLY = v));
        s.add(new Spec("SINGULAR_EXTENSION_MARGIN", -200, 200, () -> SINGULAR_EXTENSION_MARGIN, v -> SINGULAR_EXTENSION_MARGIN = v));
        s.add(new Spec("DELTA_MARGIN", 0, 1000, () -> DELTA_MARGIN, v -> DELTA_MARGIN = v));
        s.add(new Spec("DELTA_MIN_PIECE_COUNT", 0, 32, () -> DELTA_MIN_PIECE_COUNT, v -> DELTA_MIN_PIECE_COUNT = v));
        return List.copyOf(s);
    }

    /** The overridable search parameters, in a fixed order. For tests and tools. */
    public static List<Spec> searchSpecs() {
        return SEARCH_SPECS;
    }

    /** The production value of each search key, read once at class initialisation, before any override can run. */
    private static final Map<String, Integer> SEARCH_PRODUCTION = productionOf(SEARCH_SPECS);

    private static Map<String, Integer> productionOf(List<Spec> specs) {
        Map<String, Integer> m = new LinkedHashMap<>();
        for (Spec spec : specs) {
            m.put(spec.key(), spec.get().getAsInt());
        }
        return Map.copyOf(m);
    }

    /**
     * The search keys whose current value differs from production, in the fixed key order. Empty for the production
     * search. The engine prints this at startup so a match log shows which search constants were moved.
     */
    public static Map<String, Integer> searchValuesOffProduction() {
        Map<String, Integer> off = new LinkedHashMap<>();
        for (Spec spec : SEARCH_SPECS) {
            int now = spec.get().getAsInt();
            if (now != SEARCH_PRODUCTION.get(spec.key())) {
                off.put(spec.key(), now);
            }
        }
        return off;
    }

    /**
     * Reads KEY=VALUE pairs from {@code path} and updates the matching static fields. Blank lines and lines starting
     * with {@code #} are skipped. Everything else must be a known key, an integer value inside that key's range, and
     * appear once; otherwise nothing is applied and an {@link IllegalArgumentException} names the line and the key.
     * The file is validated in full before any field is written, so a bad file never leaves a half applied state.
     *
     * <p><b>Recognised keys:</b> SHIELD_RANK2, SHIELD_RANK3, OPEN_FILE_PENALTY,
     * HALF_OPEN_FILE_PENALTY, OPPOSITE_FLANK_SHIELD_SCALE, ATK_WEIGHT_KNIGHT, ATK_WEIGHT_BISHOP,
     * ATK_WEIGHT_ROOK, ATK_WEIGHT_QUEEN, KING_SAFETY_SCALE, HANGING_PENALTY,
     * PIECE_ATTACKED_BY_PAWN_MG, TEMPO, CONTEMPT_THRESHOLD, CONTEMPT_VALUE,
     * PASSED_MG_1..PASSED_MG_6, PASSED_EG_1..PASSED_EG_6, ISOLATED_MG, ISOLATED_EG, DOUBLED_MG, DOUBLED_EG, and the search constants listed in
     * {@link #searchSpecs()} (RFP_*, FUTILITY_*, RAZOR_*, LMP_*, NULL_MOVE_DEPTH_THRESHOLD, LMR_LOG_DIVISOR_X100,
     * ASPIRATION_INITIAL_DELTA_CP, SINGULAR_*, DELTA_*).
     *
     * @param path path to the override file; must be readable
     * @return the values that were applied, by key, in file order
     * @throws IOException if the file cannot be read
     * @throws IllegalArgumentException if a line is malformed, a key is unknown or repeated, or a value is out of range
     */
    public static Map<String, Integer> loadOverrides(Path path) throws IOException {
        Map<String, Spec> byKey = new HashMap<>();
        for (Spec spec : SPECS) {
            byKey.put(spec.key(), spec);
        }
        for (Spec spec : SEARCH_SPECS) {
            byKey.put(spec.key(), spec);
        }
        Map<String, Integer> parsed = new LinkedHashMap<>();
        List<String> lines = Files.readAllLines(path);
        for (int n = 0; n < lines.size(); n++) {
            String line = lines.get(n).trim();
            if (line.isEmpty() || line.startsWith("#")) continue;
            String where = "override file line " + (n + 1);
            int eq = line.indexOf('=');
            if (eq < 0) {
                throw new IllegalArgumentException(where + ": expected KEY=VALUE, got '" + line + "'");
            }
            String key = line.substring(0, eq).trim();
            String val = line.substring(eq + 1).trim();
            Spec spec = byKey.get(key);
            if (spec == null) {
                throw new IllegalArgumentException(where + ": unknown key '" + key + "'");
            }
            if (parsed.containsKey(key)) {
                throw new IllegalArgumentException(where + ": key '" + key + "' appears more than once");
            }
            int v;
            try {
                v = Integer.parseInt(val);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(where + ": key '" + key + "' needs an integer, got '" + val + "'");
            }
            if (v < spec.min() || v > spec.max()) {
                throw new IllegalArgumentException(where + ": key '" + key + "' value " + v
                        + " is outside " + spec.min() + ".." + spec.max());
            }
            parsed.put(key, v);
        }
        for (Map.Entry<String, Integer> e : parsed.entrySet()) {
            byKey.get(e.getKey()).set().accept(e.getValue());
        }
        return parsed;
    }
}
