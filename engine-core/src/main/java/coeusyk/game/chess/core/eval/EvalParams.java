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

    /** Attacker-pressure weight for enemy queens near the king. */
    public static int ATK_WEIGHT_QUEEN = 0;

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

    // -----------------------------------------------------------------------

    private EvalParams() {}

    /**
     * One overridable parameter: its key, the inclusive range an override may take, and how to read and write it.
     * The range is a sanity bound that catches a sign, unit or typo mistake. It is not a tuning range.
     */
    record Spec(String key, int min, int max, IntSupplier get, IntConsumer set) { }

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
        return List.copyOf(s);
    }

    /** The overridable parameters, in a fixed order. For tests and tools. */
    static List<Spec> specs() {
        return SPECS;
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
     * PASSED_MG_1..PASSED_MG_6, PASSED_EG_1..PASSED_EG_6.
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
