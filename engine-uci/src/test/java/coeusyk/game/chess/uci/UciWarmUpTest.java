package coeusyk.game.chess.uci;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;

/** The warm-up at the first isready must never keep isready from answering, and runs at most once. */
class UciWarmUpTest {

    private static final class FailingWarmUp extends UciApplication {
        private int runs;

        @Override
        void runWarmUp() {
            runs++;
            throw new IllegalStateException("injected");
        }
    }

    @Test
    void aFailingWarmUpIsSwallowedAndNotRepeated() {
        FailingWarmUp app = new FailingWarmUp();

        assertDoesNotThrow(app::warmUp);
        assertDoesNotThrow(app::warmUp);

        assertEquals(1, app.runs);
    }

    @Test
    void anErrorInTheWarmUpIsSwallowedToo() {
        UciApplication app = new UciApplication() {
            @Override
            void runWarmUp() {
                throw new StackOverflowError();
            }
        };

        assertDoesNotThrow(app::warmUp);
    }
}
