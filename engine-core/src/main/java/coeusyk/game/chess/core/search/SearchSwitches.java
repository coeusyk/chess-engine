package coeusyk.game.chess.core.search;

import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.Set;
import java.util.TreeSet;

/**
 * The search features that can be switched off from the command line, and the one place that reads and checks the
 * {@code vex.*} JVM properties. It exists so a measurement can turn one pruning, reduction or extension feature off at
 * a time on the production jar, and so a mistyped switch can never play as the production search.
 *
 * <p>Properties, all off by default (the production search):
 * <ul>
 *   <li>{@code -Dvex.off=<key>,<key>,...} switches each listed {@link Feature} off. Absent or empty means production.
 *   <li>{@code -Dvex.rfp=off} and {@code -Dvex.lmp=off} are the older spellings of the {@code rfp} and {@code lmp} keys,
 *       and {@code -Dvex.partialroot=off} is the only way to switch off the use of a partial root result, which is
 *       not an ablation arm (a completed fixed depth search never reaches it). They accept only {@code on} or
 *       {@code off}, and {@code on} may not contradict a {@code vex.off} list.
 *   <li>{@code -Dvex.failhighanswer=off} gives a cut-off iteration the answer it had before the move that failed high
 *       was played. Like {@code partialroot} it is not a key of {@code vex.off}: a completed fixed depth search never
 *       reaches it. It accepts only {@code on} or {@code off}.
 * </ul>
 *
 * <p>Fail closed: an unknown or empty key, a repeated key, a value other than {@code on} or {@code off}, and any
 * {@code vex.} property that is not on the allowlist raise {@link IllegalArgumentException} naming the offender. The
 * entry points call {@link #current()} before anything else, so the engine refuses to start instead of ignoring it.
 *
 * <p>The properties are read once. A {@code Searcher} copies the answer into its own fields at construction, so the
 * search itself reads no property and allocates nothing.
 */
public final class SearchSwitches {

    /** Features in the fixed order used for the echo line. {@code key()} is the spelling in {@code vex.off}. */
    public enum Feature {
        NMP("nmp"),
        RFP("rfp"),
        RAZORING("razoring"),
        FUTILITY("futility"),
        LMP("lmp"),
        LMR("lmr"),
        SEE_PRUNE("see_prune"),
        SINGULAR("singular"),
        CHECK_EXT("check_ext"),
        ASPIRATION("aspiration"),
        CORR_HIST("corr_hist"),
        QUIET_HIST("quiet_hist"),
        CONT_HIST("cont_hist"),
        Q_DELTA("q_delta"),
        Q_SEE("q_see"),
        MATE_VERIFY("mate_verify"),
        MATE_DISTANCE("mate_distance"),
        LATE_QUIET_STATIC("late_quiet_static"),
        PARTIAL_ROOT("partialroot");

        private final String key;

        Feature(String key) {
            this.key = key;
        }

        public String key() {
            return key;
        }
    }

    public static final String OFF_PROPERTY = "vex.off";

    /** Every {@code vex.} property the engine reads. Any other name starting with {@code vex.} is a mistake. */
    private static final Set<String> ALLOWED_PROPERTIES = Set.of(
            OFF_PROPERTY,
            "vex.rfp",
            "vex.lmp",
            "vex.partialroot",
            "vex.failhighanswer",
            "vex.smp.diagnostics",
            "vex.time.diagnostics",
            "vex.test.drainDelayMs",
            "vex.nodeAccounting",
            // Not read by the engine: the build's bundled-network property, which Maven hands on to every test JVM.
            "vex.networkDir");

    /** Echo prefix, followed by the keys that are off. Printed only when at least one is off. */
    public static final String ECHO_PREFIX = "info string search switches off: ";

    private static final SearchSwitches PRODUCTION = new SearchSwitches(EnumSet.noneOf(Feature.class), true);
    private static SearchSwitches current;

    private final EnumSet<Feature> off;
    private final boolean failHighAnswer;

    private SearchSwitches(EnumSet<Feature> off, boolean failHighAnswer) {
        this.off = off;
        this.failHighAnswer = failHighAnswer;
    }

    /** No feature switched off. */
    public static SearchSwitches production() {
        return PRODUCTION;
    }

    /** Switches off the given features. For tests that must not touch the JVM properties. */
    public static SearchSwitches withOff(Feature... features) {
        EnumSet<Feature> set = EnumSet.noneOf(Feature.class);
        for (Feature f : features) {
            set.add(f);
        }
        return new SearchSwitches(set, true);
    }

    /**
     * The switches of this JVM, parsed once from {@link System#getProperties()}. A parse error is not cached, so every
     * caller sees it until the property is fixed.
     *
     * @throws IllegalArgumentException when any {@code vex.} property is invalid
     */
    public static synchronized SearchSwitches current() {
        if (current == null) {
            current = parse(System.getProperties());
        }
        return current;
    }

    /** Parses and checks the {@code vex.} entries of {@code properties}. Fail closed, see the class comment. */
    public static SearchSwitches parse(Properties properties) {
        List<String> unknown = new ArrayList<>();
        for (String name : new TreeSet<>(properties.stringPropertyNames())) {
            if (looksLikeVexProperty(name) && !ALLOWED_PROPERTIES.contains(name)) {
                unknown.add(name);
            }
        }
        if (!unknown.isEmpty()) {
            throw new IllegalArgumentException("unknown property -D" + unknown.get(0) + " (allowed: "
                    + String.join(", ", new TreeSet<>(ALLOWED_PROPERTIES)) + ")");
        }

        EnumSet<Feature> off = EnumSet.noneOf(Feature.class);
        String list = properties.getProperty(OFF_PROPERTY);
        if (list != null && !list.isEmpty()) {
            // A trailing comma yields no empty element in String.split, so split with a negative limit to keep it.
            for (String key : list.split(",", -1)) {
                Feature f = byKey(key);
                if (f == null) {
                    throw new IllegalArgumentException(OFF_PROPERTY + ": "
                            + (key.isEmpty() ? "empty key" : "unknown key '" + key + "'") + " in '" + list
                            + "' (known: " + knownKeys() + ")");
                }
                if (!off.add(f)) {
                    throw new IllegalArgumentException(OFF_PROPERTY + ": repeated key '" + key + "' in '" + list + "'");
                }
            }
        }
        legacy(properties, "vex.rfp", Feature.RFP, off);
        legacy(properties, "vex.lmp", Feature.LMP, off);
        legacy(properties, "vex.partialroot", Feature.PARTIAL_ROOT, off);
        String answer = properties.getProperty("vex.failhighanswer", "on");
        if (!"on".equalsIgnoreCase(answer) && !"off".equalsIgnoreCase(answer)) {
            throw new IllegalArgumentException("-Dvex.failhighanswer must be on or off, got '" + answer + "'");
        }
        return new SearchSwitches(off, "on".equalsIgnoreCase(answer));
    }

    /** True unless {@code -Dvex.failhighanswer=off}. */
    public boolean failHighAnswer() {
        return failHighAnswer;
    }

    /**
     * True for {@code vex} in any case followed by {@code .}, {@code _} or {@code -}. A near miss such as
     * {@code -DVEX.off=lmr} or {@code -Dvex_off=lmr} must not be ignored, so every such name that is not an exact
     * allowed name is rejected.
     */
    private static boolean looksLikeVexProperty(String name) {
        if (name.length() < 4 || !name.regionMatches(true, 0, "vex", 0, 3)) {
            return false;
        }
        char c = name.charAt(3);
        return c == '.' || c == '_' || c == '-';
    }

    private static void legacy(Properties properties, String property, Feature feature, EnumSet<Feature> off) {
        String value = properties.getProperty(property);
        if (value == null) {
            return;
        }
        if ("off".equalsIgnoreCase(value)) {
            off.add(feature);
        } else if ("on".equalsIgnoreCase(value)) {
            if (off.contains(feature)) {
                throw new IllegalArgumentException("-D" + property + "=on contradicts " + OFF_PROPERTY + " listing '"
                        + feature.key() + "'");
            }
        } else {
            throw new IllegalArgumentException("-D" + property + " must be on or off, got '" + value + "'");
        }
    }

    /** The feature for a {@code vex.off} key. {@code partialroot} is not an ablation arm and has its own property only. */
    private static Feature byKey(String key) {
        for (Feature f : Feature.values()) {
            if (f != Feature.PARTIAL_ROOT && f.key.equals(key)) {
                return f;
            }
        }
        return null;
    }

    private static String knownKeys() {
        StringBuilder sb = new StringBuilder();
        for (Feature f : Feature.values()) {
            if (f == Feature.PARTIAL_ROOT) {
                continue;
            }
            if (sb.length() > 0) {
                sb.append(',');
            }
            sb.append(f.key);
        }
        return sb.toString();
    }

    /** The feature each search constant of the override file belongs to. A constant has no effect while its feature is off. */
    private static final Map<String, Feature> PARAMETER_FEATURE = Map.ofEntries(
            Map.entry("RFP_MAX_DEPTH", Feature.RFP),
            Map.entry("RFP_MARGIN", Feature.RFP),
            Map.entry("FUTILITY_MARGIN_DEPTH_1", Feature.FUTILITY),
            Map.entry("FUTILITY_MARGIN_DEPTH_2", Feature.FUTILITY),
            Map.entry("RAZOR_MARGIN_DEPTH_1", Feature.RAZORING),
            Map.entry("RAZOR_MARGIN_DEPTH_2", Feature.RAZORING),
            Map.entry("LMP_MAX_DEPTH", Feature.LMP),
            Map.entry("LMP_COUNT_1", Feature.LMP),
            Map.entry("LMP_COUNT_2", Feature.LMP),
            Map.entry("LMP_COUNT_3", Feature.LMP),
            Map.entry("LMP_IMPROVING_COUNT_1", Feature.LMP),
            Map.entry("LMP_IMPROVING_COUNT_2", Feature.LMP),
            Map.entry("LMP_IMPROVING_COUNT_3", Feature.LMP),
            Map.entry("NULL_MOVE_DEPTH_THRESHOLD", Feature.NMP),
            Map.entry("LMR_LOG_DIVISOR_X100", Feature.LMR),
            Map.entry("ASPIRATION_INITIAL_DELTA_CP", Feature.ASPIRATION),
            Map.entry("SINGULAR_DEPTH_THRESHOLD", Feature.SINGULAR),
            Map.entry("SINGULAR_MARGIN_PER_PLY", Feature.SINGULAR),
            Map.entry("SINGULAR_EXTENSION_MARGIN", Feature.SINGULAR),
            Map.entry("DELTA_MARGIN", Feature.Q_DELTA),
            Map.entry("DELTA_MIN_PIECE_COUNT", Feature.Q_DELTA));

    /** The feature a search constant of the override file belongs to, or {@code null} for any other key. */
    public static Feature featureOfParameter(String key) {
        return PARAMETER_FEATURE.get(key);
    }

    /**
     * Refuses a moved search constant whose feature is switched off, because it would be accepted and echoed and then
     * change nothing, and a tuning run would spend its budget on a flat parameter.
     *
     * @param moved the search constants whose value differs from production, by key
     * @throws IllegalArgumentException naming the first such key and the switch
     */
    public void requireLiveParameters(Map<String, Integer> moved) {
        for (String key : moved.keySet()) {
            Feature feature = PARAMETER_FEATURE.get(key);
            if (feature != null && off(feature)) {
                String older = feature == Feature.RFP || feature == Feature.LMP ? " or -Dvex." + feature.key() + "=off" : "";
                throw new IllegalArgumentException(key + " is moved but the " + feature.key() + " switch is off (-D"
                        + OFF_PROPERTY + "=" + feature.key() + older + "), so it would have no effect");
            }
        }
    }

    /** True when the feature is switched off. */
    public boolean off(Feature feature) {
        return off.contains(feature);
    }

    /** True when the feature runs as in production. */
    public boolean on(Feature feature) {
        return !off.contains(feature);
    }

    /** The echo line naming the keys that are off in the fixed order, or {@code null} for the production search. */
    public String echoLine() {
        if (off.isEmpty() && failHighAnswer) {
            return null;
        }
        StringBuilder sb = new StringBuilder(ECHO_PREFIX);
        boolean first = true;
        for (Feature f : off) {
            if (!first) {
                sb.append(',');
            }
            sb.append(f.key);
            first = false;
        }
        if (!failHighAnswer) {
            sb.append(first ? "" : ",").append("failhighanswer");
        }
        return sb.toString();
    }
}
