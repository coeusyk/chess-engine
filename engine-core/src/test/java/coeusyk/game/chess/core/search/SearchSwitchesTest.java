package coeusyk.game.chess.core.search;

import coeusyk.game.chess.core.search.SearchSwitches.Feature;
import org.junit.jupiter.api.Test;

import java.util.Properties;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Parsing and failing closed for the {@code vex.*} search properties. Nothing here searches: the per key effect on the
 * search is in {@link SearchSwitchEffectTest}.
 */
class SearchSwitchesTest {

    private static Properties props(String... nameValue) {
        Properties p = new Properties();
        for (int i = 0; i < nameValue.length; i += 2) {
            p.setProperty(nameValue[i], nameValue[i + 1]);
        }
        return p;
    }

    private static String errorOf(Properties p) {
        return assertThrows(IllegalArgumentException.class, () -> SearchSwitches.parse(p)).getMessage();
    }

    @Test
    void noPropertyIsTheProductionSearchAndPrintsNothing() {
        SearchSwitches sw = SearchSwitches.parse(new Properties());
        for (Feature f : Feature.values()) {
            assertTrue(sw.on(f), f.key());
            assertFalse(sw.off(f), f.key());
        }
        assertNull(sw.echoLine());
    }

    @Test
    void anEmptyOffListIsTheProductionSearch() {
        SearchSwitches sw = SearchSwitches.parse(props("vex.off", ""));
        assertNull(sw.echoLine());
    }

    @Test
    void everyKeyTurnsOnlyItsOwnFeatureOff() {
        for (Feature f : Feature.values()) {
            if (f == Feature.PARTIAL_ROOT) {
                continue;
            }
            SearchSwitches sw = SearchSwitches.parse(props("vex.off", f.key()));
            for (Feature other : Feature.values()) {
                assertEquals(other == f, sw.off(other), f.key() + " off, checking " + other.key());
            }
            assertEquals(SearchSwitches.ECHO_PREFIX + f.key(), sw.echoLine());
        }
    }

    @Test
    void thePartialRootResultIsNotAnAblationKey() {
        assertTrue(errorOf(props("vex.off", "partialroot")).contains("'partialroot'"));
    }

    @Test
    void theEchoListsTheKeysInFixedOrderWhateverTheOrderOfTheRequest() {
        SearchSwitches sw = SearchSwitches.parse(props("vex.off", "q_see,lmr,nmp"));
        assertEquals(SearchSwitches.ECHO_PREFIX + "nmp,lmr,q_see", sw.echoLine());
    }

    @Test
    void anUnknownKeyIsRefusedAndNamed() {
        String message = errorOf(props("vex.off", "lmr,bogus"));
        assertTrue(message.contains("'bogus'"), message);
        assertTrue(message.contains("vex.off"), message);
    }

    @Test
    void aKeyIsMatchedExactlyWithoutCaseFoldingOrTrimming() {
        assertTrue(errorOf(props("vex.off", "LMR")).contains("'LMR'"));
        assertTrue(errorOf(props("vex.off", "lmr, rfp")).contains("' rfp'"));
    }

    @Test
    void anEmptyElementIsRefused() {
        assertTrue(errorOf(props("vex.off", "lmr,,rfp")).contains("empty key"));
        assertTrue(errorOf(props("vex.off", "lmr,")).contains("empty key"));
        assertTrue(errorOf(props("vex.off", ",lmr")).contains("empty key"));
    }

    @Test
    void aRepeatedKeyIsRefusedAndNamed() {
        String message = errorOf(props("vex.off", "lmr,rfp,lmr"));
        assertTrue(message.contains("repeated key 'lmr'"), message);
    }

    @Test
    void aMistypedVexPropertyNameIsRefusedAndNamed() {
        String message = errorOf(props("vex.of", "lmr"));
        assertTrue(message.contains("-Dvex.of"), message);
        assertTrue(errorOf(props("vex.rfp.depth", "3")).contains("-Dvex.rfp.depth"));
    }

    @Test
    void aVexPropertyInAnotherCaseOrWithAnotherSeparatorIsRefusedAndNotIgnored() {
        assertTrue(errorOf(props("VEX.off", "lmr")).contains("-DVEX.off"));
        assertTrue(errorOf(props("Vex.off", "lmr")).contains("-DVex.off"));
        assertTrue(errorOf(props("vEx.rfp", "off")).contains("-DvEx.rfp"));
        assertTrue(errorOf(props("vex_off", "lmr")).contains("-Dvex_off"));
        assertTrue(errorOf(props("VEX-off", "lmr")).contains("-DVEX-off"));
        // Case variants of an allowed exact name are not the allowed name.
        assertTrue(errorOf(props("vex.OFF", "lmr")).contains("-Dvex.OFF"));
    }

    @Test
    void propertiesThatMerelyStartWithVexLettersAreNotTouched() {
        // No separator after "vex": not a switch name, and the engine does not own the namespace.
        assertNull(SearchSwitches.parse(props("vexillology", "on", "vex", "x", "Vexed.thing", "1")).echoLine());
    }

    @Test
    void theOtherVexPropertiesTheEngineReadsAreAllowed() {
        Properties p = props("vex.smp.diagnostics", "true", "vex.time.diagnostics", "true",
                "vex.test.drainDelayMs", "10");
        assertNull(SearchSwitches.parse(p).echoLine());
    }

    @Test
    void propertiesOutsideTheVexNamespaceAreIgnored() {
        assertNull(SearchSwitches.parse(props("java.version", "x", "vexillology", "y")).echoLine());
    }

    @Test
    void theOlderSpellingsAreStillSwitchesAndShareTheKeysOfTheList() {
        SearchSwitches sw = SearchSwitches.parse(props("vex.rfp", "off", "vex.lmp", "OFF", "vex.partialroot", "off"));
        assertTrue(sw.off(Feature.RFP));
        assertTrue(sw.off(Feature.LMP));
        assertTrue(sw.off(Feature.PARTIAL_ROOT));
        assertEquals(SearchSwitches.ECHO_PREFIX + "rfp,lmp,partialroot", sw.echoLine());
    }

    @Test
    void theOlderSpellingsAcceptOnlyOnOrOff() {
        for (String name : new String[] {"vex.rfp", "vex.lmp", "vex.partialroot"}) {
            assertTrue(errorOf(props(name, "of")).contains("-D" + name + " must be on or off, got 'of'"), name);
            assertTrue(errorOf(props(name, "")).contains("-D" + name), name);
            assertTrue(errorOf(props(name, "false")).contains("-D" + name), name);
            assertNull(SearchSwitches.parse(props(name, "on")).echoLine(), name);
        }
    }

    @Test
    void onMayNotContradictTheList() {
        assertTrue(errorOf(props("vex.off", "rfp", "vex.rfp", "on")).contains("contradicts"));
        // The same feature off through both spellings is not a conflict.
        assertEquals(SearchSwitches.ECHO_PREFIX + "rfp", SearchSwitches.parse(props("vex.off", "rfp", "vex.rfp", "off")).echoLine());
    }

    @Test
    void theAblationKeysAreTheSpecifiedOnes() {
        StringBuilder keys = new StringBuilder();
        for (Feature f : Feature.values()) {
            if (f != Feature.PARTIAL_ROOT) {
                keys.append(f.key()).append(' ');
            }
        }
        assertEquals("nmp rfp razoring futility lmp lmr see_prune singular check_ext aspiration corr_hist quiet_hist "
                + "cont_hist q_delta q_see mate_verify mate_distance late_quiet_static ", keys.toString());
    }
}
