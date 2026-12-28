"""Lab only, never merged. Patches a source tree before it is built. Every anchor must occur exactly once.

python3 instrument.py SRC count   entries of alphaBeta and quiescence, printed per depth with -Dlab.count=true
python3 instrument.py SRC diag    (candidate only) a second record of the moves kept inside Board, compared with the
                                  two earlier moves of the continuation history at every node that orders moves, where
                                  the second pass over skipped moves starts, and where a history is updated. A mismatch
                                  halts the process with status 3. -Dlab.break=true plants a defect (a null move keeps
                                  the key of the earlier move at its ply) that the check must report.
"""
import pathlib
import sys

src, mode = pathlib.Path(sys.argv[1]), sys.argv[2]
CORE = src / "engine-core/src/main/java/coeusyk/game/chess/core"
SEARCHER = CORE / "search/Searcher.java"
BOARD = CORE / "models/Board.java"


def patch(path, anchor, text, where="after"):
    code = path.read_text()
    assert code.count(anchor) == 1, f"{path.name}: {code.count(anchor)} times: {anchor!r}"
    new = {"after": anchor + text, "before": text + anchor, "replace": text}[where]
    path.write_text(code.replace(anchor, new))


PRINT_AT = "            // Stop before starting the next depth if the soft time budget or node budget is\n"
FIELDS_AT = "    private long mateVerifications;\n"

if mode == "count":
    patch(SEARCHER, FIELDS_AT, '    private static final boolean LAB_COUNT = Boolean.getBoolean("lab.count");\n'
          "    private long labEntries;\n    private long labSkips;\n")
    patch(SEARCHER, "                lateQuietStaticSkips++;\n", "                labSkips++;\n")
    patch(SEARCHER, "        aborted = false;\n        timeStats.reset();\n", "        labEntries = 0;\n        labSkips = 0;\n")
    patch(SEARCHER, "        if (ACCT) acctAbEntries++;\n", "        labEntries++;\n")
    patch(SEARCHER, "        quiescenceNodes++;\n", "        labEntries++;\n")
    patch(SEARCHER, PRINT_AT, "            if (LAB_COUNT) {\n"
          '                System.out.println("info string lab depth " + depth + " entries " + labEntries);\n'
          '                System.out.println("info string lab skips " + depth + " " + labSkips);\n'
          "            }\n\n", "before")
else:
    patch(BOARD, "    public void makeMove(Move move) {\n",
          "    // Lab only: the key of every move on the board, computed here and not by the searcher.\n"
          "    public final int[] shadow = new int[4096];\n"
          "    public int shadowSize;\n\n", "before")
    patch(BOARD, "    public void makeMove(int packed) {\n",
          "        int labPiece = getPiece(Move.from(packed));\n"
          "        shadow[shadowSize++] = (Piece.type(labPiece) - 1 + (Piece.isWhite(labPiece) ? 0 : 6)) * 64"
          " + Move.to(packed);\n")
    patch(BOARD, "    public void unmakeMove() {\n", "        shadowSize--;\n")
    patch(BOARD, "    public NullMoveState makeNullMove() {\n", "        shadow[shadowSize++] = -1;\n")
    patch(BOARD, "    public void unmakeNullMove(NullMoveState state) {\n", "        shadowSize--;\n")

    patch(SEARCHER, FIELDS_AT,
          '    private static final boolean LAB_BREAK = Boolean.getBoolean("lab.break");\n'
          "    private static int labBase;\n"
          "    // nodes checked, second passes, moves searched in a second pass, updates, updates in a second pass\n"
          "    private static final long[] LAB = new long[5];\n"
          '    private static final boolean LAB_BREAK_TRIED = Boolean.getBoolean("lab.breaktried");\n'
          "    // late quiets skipped, updates at nodes that skipped one\n"
          "    private static final long[] LAB_SKIPS = new long[2];\n"
          "    static {\n"
          "        Runtime.getRuntime().addShutdownHook(new Thread(() -> System.out.println(\n"
          '                "info string lab diag " + java.util.Arrays.toString(LAB)\n'
          '                + "\\ninfo string lab skipdiag " + java.util.Arrays.toString(LAB_SKIPS))));\n'
          "    }\n\n"
          "    private void labCheck(Board board, int ply, int one, int two, String where) {\n"
          "        int size = board.shadowSize;\n"
          "        int realOne = ply >= 1 ? board.shadow[size - 1] : -1;\n"
          "        int realTwo = ply >= 2 ? board.shadow[size - 2] : -1;\n"
          "        boolean depthRight = size - labBase == ply;\n"
          "        boolean arrayRight = (ply < 1 || lineKeys[ply - 1] == realOne) && (ply < 2 || lineKeys[ply - 2] == realTwo);\n"
          "        if (!depthRight || one != realOne || two != realTwo || !arrayRight) {\n"
          "            labFail(where + \" ply \" + ply + \" record \" + (size - labBase) + \" keys \" + one + \" \" + two\n"
          '                    + " real " + realOne + " " + realTwo);\n'
          "        }\n"
          "    }\n\n"
          "    private static void labFail(String what) {\n"
          '        System.out.println("info string lab MISMATCH " + what);\n'
          "        System.out.flush();\n"
          "        Runtime.getRuntime().halt(3);\n"
          "    }\n\n")
    patch(SEARCHER, "    private RootResult searchRoot(\n", "    // Lab only: the record's size at the root is taken on entry.\n",
          "before")
    patch(SEARCHER, "            List<Move> excludedRootMoves\n    ) {\n        ArrayList<Move> moves = rootMoveList;\n",
          "            List<Move> excludedRootMoves\n    ) {\n        labBase = board.shadowSize;\n"
          "        ArrayList<Move> moves = rootMoveList;\n", "replace")
    patch(SEARCHER, "        int twoPliesBack = ply >= 2 ? lineKeys[ply - 2] : QuietHistory.NO_MOVE;\n",
          '        labCheck(board, ply, onePlyBack, twoPliesBack, "order");\n'
          "        LAB[0]++;\n"
          "        boolean labUpdated = false;\n"
          "        int[] labSkipped = new int[256];\n"
          "        int labSkippedCount = 0;\n")
    # A quiet left out by late quiet pruning must not be in the list of tried quiets when a history is lowered.
    # -Dlab.breaktried=true plants that defect.
    patch(SEARCHER, "                lateQuietStaticSkips++;\n",
          "                labSkipped[labSkippedCount++] = move;\n"
          "                LAB_SKIPS[0]++;\n"
          "                if (LAB_BREAK_TRIED && quietsTriedCount < MAX_QUIETS_TRACKED) quietsTriedAtPly[quietsTriedCount++] = move;\n")
    patch(SEARCHER, "                searchingSkipped = true;\n",
          '                labCheck(board, ply, onePlyBack, twoPliesBack, "second pass");\n'
          "                LAB[1]++;\n")
    patch(SEARCHER, "            if (ACCT) acctAbMakes++;\n", "            if (searchingSkipped) LAB[2]++;\n")
    patch(SEARCHER, "                    if (continuation != null) {\n",
          '                        labCheck(board, ply, onePlyBack, twoPliesBack, "update");\n'
          '                        if (labUpdated) labFail("two updates at one node, ply " + ply);\n'
          "                        labUpdated = true;\n"
          "                        if (labSkippedCount > 0) LAB_SKIPS[1]++;\n"
          "                        for (int a = 0; a < quietsTriedCount; a++) {\n"
          "                            for (int b = 0; b < labSkippedCount; b++) {\n"
          "                                if (quietsTriedAtPly[a] == labSkipped[b]) labFail(\"skipped quiet penalised, ply \" + ply);\n"
          "                            }\n"
          "                            if (quietsTriedAtPly[a] == move) labFail(\"cutoff move also penalised, ply \" + ply);\n"
          "                            for (int b = 0; b < a; b++) {\n"
          "                                if (quietsTriedAtPly[a] == quietsTriedAtPly[b]) {\n"
          '                                    labFail("one move penalised twice, ply " + ply);\n'
          "                                }\n"
          "                            }\n"
          "                        }\n"
          "                        LAB[3]++;\n"
          "                        if (searchingSkipped) LAB[4]++;\n")
    patch(SEARCHER, "            lineKeys[ply] = QuietHistory.NO_MOVE;\n",
          "            if (!LAB_BREAK) lineKeys[ply] = QuietHistory.NO_MOVE;\n", "replace")
print(f"instrumented {mode} in {src.name}")
