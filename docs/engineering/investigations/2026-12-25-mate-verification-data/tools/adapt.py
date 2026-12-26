"""adapt.py SRC_TOOLS OUT_DIR   derives the diagnostic for the corrected engine from the committed one; every edit must match once"""
import sys
src,out=sys.argv[1:3]
def edit(name,to,pairs):
    t=open(f'{src}/{name}').read().replace('\r\n','\n')
    for a,b in pairs:
        assert t.count(a)==1,(name,t.count(a),a); t=t.replace(a,b)
    open(f'{out}/{to}','w').write(t)
edit('MateDiag.java.txt','MateDiag.java',[
('    int iteration;\n','''    int iteration;

    // ---- Verification passes: cost and outcome. A cost is alphaBeta calls plus quiescence nodes below the pass. ----
    final boolean[] verifying = new boolean[N];
    final long[] costAtStart = new long[N];
    final int[] searchedAtStart = new int[N], skippedAtStart = new int[N], claimAtStart = new int[N];
    long entries;
    int openPasses;

    void verifyStart(int ply, int claim, long qNodes) {
        verifying[ply] = true;
        openPasses++;
        costAtStart[ply] = entries + qNodes;
        searchedAtStart[ply] = nSearched[ply];
        skippedAtStart[ply] = nSkipped[ply];
        claimAtStart[ply] = claim;
        add("verify, passes", 1);
        if (nSearched[ply] == 0) add("verify, passes, no move searched before", 1);
    }

    void verifyEnd(Board b, int ply, int depth, int best, int alpha, int beta, long qNodes, boolean aborted) {
        if (!verifying[ply]) return;
        verifying[ply] = false;
        openPasses--;
        long cost = entries + qNodes - costAtStart[ply];
        String outcome = aborted ? "aborted" : best >= beta ? "fails high" : mated(best) ? "claim stands" : "claim withdrawn";
        add("verify, " + outcome, 1);
        add("verify, moves searched", nSearched[ply] - searchedAtStart[ply]);
        if (openPasses == 0) add("verify, cost, outermost passes", cost); else add("verify, nested passes", 1);
        OUT.println(String.join("\\t", "V", "" + searches, b.toFen(), "" + ply, "" + depth, "" + claimAtStart[ply], "" + best,
                "" + alpha, "" + beta, "" + skippedAtStart[ply], "" + (nSearched[ply] - searchedAtStart[ply]), "" + cost, outcome,
                openPasses == 0 ? "outer" : "nested", "" + iteration, root));
    }
'''),
('''    void enter(int ply) {
''','''    void enter(int ply) {
        entries++;
'''),
('''    void exit(Board b, int ply, int value, boolean aborted) {
''','''    void exit(Board b, int ply, int value, boolean aborted, long qNodes) {
        if (aborted) verifyEnd(b, ply, 0, value, 0, 0, qNodes, true);
'''),
('''    void child(int ply, int move, int score) {
''','''    /** A skip counts only until the move is really searched, so a move the correction forgets still makes a source. */
    private void unskip(int ply, int move) {
        for (int i = 0; i < nSkipped[ply]; i++) {
            if (skipped[ply][i] != move) continue;
            if (rule[ply][i] == 'F') futility[ply]--;
            else if (rule[ply][i] == 'S') capture[ply]--;
            else late[ply]--;
            nSkipped[ply]--;
            System.arraycopy(skipped[ply], i + 1, skipped[ply], i, nSkipped[ply] - i);
            System.arraycopy(rule[ply], i + 1, rule[ply], i, nSkipped[ply] - i);
            return;
        }
    }

    void child(int ply, int move, int score) {
        unskip(ply, move);
        for (int i = 0; i < nSearched[ply]; i++) if (searched[ply][i] == move) add("verify, MOVE SEARCHED TWICE", 1);
'''),
('                TOTAL.forEach(','                TOTAL.putIfAbsent("verify, passes", 0L);\n                TOTAL.forEach('),
])
edit('instrument.py','instrument.py',[
('md.exit(board, ply, value, aborted);','md.exit(board, ply, value, aborted, quiescenceNodes);'),
("""                }
                moveIndex++;''','''                    phase21WideLosingCaptureSkips++;
                }
                md.skip(ply, move, 'S');
                moveIndex++;''')
""","""                }
                moves[skippedCount++] = move;''','''                    phase21WideLosingCaptureSkips++;
                }
                md.skip(ply, move, 'S');
                moves[skippedCount++] = move;''')
r('                mateVerifications++;\\n','                mateVerifications++;\\n                md.verifyStart(ply, bestScore == -INF ? alpha : bestScore, quiescenceNodes);\\n')
"""),
("""r('''        if (bestScore == -INF) {
            return alpha;
        }
''','''        if (bestScore == -INF) {
""","""r('''        if (bestScore == -INF) {
            return alpha;
        }
''','''        md.verifyEnd(board, ply, effectiveDepth, bestScore, alphaOrig, beta, quiescenceNodes, false);
        if (bestScore == -INF) {
"""),
])
