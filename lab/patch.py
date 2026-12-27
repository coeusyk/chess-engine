"""Lab instrumentation, applied to a source tree before it is built: python3 patch.py TREE [--gate]
-Dlab.entries=true prints the entries (alpha-beta and quiescence) consumed after each iteration of a node-limited search.
-Dlab.tie=K permutes moves of equal ordering score by a hash of position and K (a change of the tree without intent).
--gate adds -Dlab.iirAll=true to the node-type tree: the reduction then applies at every node type."""
import sys
from pathlib import Path

S = Path(sys.argv[1]) / "engine-core/src/main/java/coeusyk/game/chess/core/search"


def sub(text, old, new, count):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


o = (S / "MoveOrderer.java").read_text()
call = "        int[] scoringBuffer = scoringBufferForPly(ply);\n"
assert o.count(call) == 3, o.count(call)
parts = o.split(call)
# The three overloads in file order: list moves, int moves, list moves. The int one is the search's.
kinds = ["moves", "moves, moveCount", "moves"]
o = parts[0]
for kind, rest in zip(kinds, parts[1:]):
    o += f"        if (LAB_TIE != 0) labPermute(board, {kind});\n" + call + rest
end = o.rindex("}")
o = o[:end] + """
    private static final long LAB_TIE = Long.getLong("lab.tie", 0L);

    private static long labMix(long z) {
        z = (z ^ (z >>> 30)) * 0xBF58476D1CE4E5B9L;
        z = (z ^ (z >>> 27)) * 0x94D049BB133111EBL;
        return z ^ (z >>> 31);
    }

    private static void labPermute(Board board, int[] moves, int count) {
        long s = board.getZobristHash() ^ (LAB_TIE * 0x9E3779B97F4A7C15L);
        for (int i = count - 1; i > 0; i--) {
            s += 0x9E3779B97F4A7C15L;
            int j = (int) Long.remainderUnsigned(labMix(s), i + 1);
            int t = moves[i];
            moves[i] = moves[j];
            moves[j] = t;
        }
    }

    private static void labPermute(Board board, List<Move> moves) {
        java.util.Collections.shuffle(moves, new java.util.Random(labMix(board.getZobristHash() ^ (LAB_TIE * 0x9E3779B97F4A7C15L))));
    }
}
"""
(S / "MoveOrderer.java").write_text(o)

s = (S / "Searcher.java").read_text()
s = sub(s, "    private long acctAbEntries;\n",
        "    private long acctAbEntries;\n    private static final boolean LAB_ENTRIES = Boolean.getBoolean(\"lab.entries\");\n", 1)
s = sub(s, "                    listener.onIteration(info);\n",
        "                    if (LAB_ENTRIES && nodeBudget != null) {\n"
        "                        System.out.println(\"info string entries \" + nodeBudget.nodesConsumed() + \" depth \" + depth);\n"
        "                    }\n                    listener.onIteration(info);\n", 1)
if "--gate" in sys.argv:
    s = sub(s, "return iirEnabled && pvOrCutNode && depth >= IIR_MIN_DEPTH",
            "return iirEnabled && (pvOrCutNode || Boolean.getBoolean(\"lab.iirAll\")) && depth >= IIR_MIN_DEPTH", 1)
(S / "Searcher.java").write_text(s)
