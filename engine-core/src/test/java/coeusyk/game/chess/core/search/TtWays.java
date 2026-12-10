package coeusyk.game.chess.core.search;

/**
 * Tables of a fixed bucket width, so that every width runs in one JVM whatever {@code -Dvex.tt.ways} says. The
 * production table returns the JVM constant from {@link TranspositionTable#ways()}; these subclasses override it
 * with a literal. The override is read while the constructor allocates the array, so it must stay a constant.
 */
final class TtWays {

    private TtWays() {
    }

    static TranspositionTable table(int ways, int sizeMb) {
        switch (ways) {
            case 1:
                return new One(sizeMb);
            case 2:
                return new Two(sizeMb);
            case 4:
                return new Four(sizeMb);
            default:
                throw new IllegalArgumentException("ways must be 1, 2 or 4, was " + ways);
        }
    }

    private static final class One extends TranspositionTable {
        One(int sizeMb) {
            super(sizeMb);
        }

        @Override
        int ways() {
            return 1;
        }
    }

    private static final class Two extends TranspositionTable {
        Two(int sizeMb) {
            super(sizeMb);
        }

        @Override
        int ways() {
            return 2;
        }
    }

    private static final class Four extends TranspositionTable {
        Four(int sizeMb) {
            super(sizeMb);
        }

        @Override
        int ways() {
            return 4;
        }
    }
}
