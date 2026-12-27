"""instrument.py Searcher.java   adds the MateDiag calls; every replacement must match exactly once"""
import sys
p=sys.argv[1]; t=open(p).read(); crlf='\r\n' in t; t=t.replace('\r\n','\n')
def r(a,b,n=1):
    global t
    assert t.count(a)==n,(t.count(a),a); t=t.replace(a,b)
def after(a,b): r(a,a+b)
sig=t[t.index('    private int alphaBeta(\n'):]; sig=sig[:sig.index(') {\n')+4]
args='board, depth, ply, alpha, beta, shouldStopHard, previousMoveWasNull, extensionsUsed, maxExtensions, inSingularitySearch'
r(sig,'    private final MateDiag md = new MateDiag();\n\n'+sig+f'''        md.enter(ply);
        int value = alphaBeta0({args});
        md.exit(board, ply, value, aborted);
        return value;
    }}

'''+sig.replace('alphaBeta(','alphaBeta0('))
after('        board.markSearchRoot();\n','        md.begin(board);\n')
after('        boolean ttHit = ttData != TranspositionTable.MISS;\n','        md.probe(zobrist, ttHit, ttHit ? TranspositionTable.scoreOf(ttData) : 0);\n')
r('''            staticEval += correctionHistory[colorIdx][pawnKey]''','''            md.corrRead(colorIdx, pawnKey, correctionHistory[colorIdx][pawnKey]);
            staticEval += correctionHistory[colorIdx][pawnKey]''')
r('            int nullScore = -alphaBeta(','            md.into(ply, 0, false);\n            int nullScore = -alphaBeta(')
r('            if (nullScore >= beta) {\n','            md.nullChild(nullScore >= beta);\n            if (nullScore >= beta) {\n')
r('            SingularityResult singularity = runSingularitySearch(','            md.singularRead(zobrist, TranspositionTable.scoreOf(ttData));\n            SingularityResult singularity = runSingularitySearch(')
r('            int score = -alphaBeta(\n                    board,\n                    Math.max(0, reducedDepth - 1),','            md.into(ply, move, true);\n            int score = -alphaBeta(\n                    board,\n                    Math.max(0, reducedDepth - 1),')
r('''            if (singularity == SingularityResult.SINGULAR) {
''','''            md.singularResult(board, ply, effectiveDepth, ttData, singularity, alpha, beta);
            if (singularity == SingularityResult.SINGULAR) {
''')
r('''                return SingularityResult.ABORTED;
            }
''','''                return SingularityResult.ABORTED;
            }
            md.singularChild();
''')
r('''                    phase21WideLosingCaptureSkips++;
                }
                moveIndex++;''','''                    phase21WideLosingCaptureSkips++;
                }
                md.skip(ply, move, 'S');
                moveIndex++;''')
r('                    lmpSkips++;\n',"                    lmpSkips++;\n                    md.skip(ply, move, 'L');\n")
r('                futilitySkips++;\n',"                futilitySkips++;\n                md.skip(ply, move, 'F');\n")
r('''            if (ACCT) acctAbMakes++;
            board.makeMove(move);''','''            if (ACCT) acctAbMakes++;
            md.into(ply, move, false);
            board.makeMove(move);''')
r('''                return bestScore == -INF ? alpha : bestScore;
            }

            if (score > bestScore) {
                bestScore = score;''','''                return bestScore == -INF ? alpha : bestScore;
            }

            md.child(ply, move, score);
            if (score > bestScore) {
                md.best(ply);
                bestScore = score;''')
r('                    storeKillerMove(ply, move);\n                    if (quietHistoryUpdatesEnabled) {','                    md.quietReward(score);\n                    storeKillerMove(ply, move);\n                    if (quietHistoryUpdatesEnabled) {')
r('''        if (bestScore == -INF) {
            return alpha;
        }
''','''        if (bestScore == -INF) {
            md.empty(board, ply, effectiveDepth, alphaOrig, beta, staticEvalRaw, staticEval, inSingularitySearch);
            return alpha;
        }
''')
r('''            TTBound bound = resolveBound(bestScore, alphaOrig, beta);
''','''            TTBound bound = resolveBound(bestScore, alphaOrig, beta);
            md.finish(board, ply, effectiveDepth, bestScore, alphaOrig, beta, staticEvalRaw, staticEval, inSingularitySearch);
''')
after('                transpositionTable.store(zobrist, bestMove, searchedDepth, scoreToTT(bestScore, ply), bound);\n','                md.store(zobrist, ply, bestScore, bound, transpositionTable.probeData(zobrist));\n')
r('                int weight = Math.min(CORRECTION_HISTORY_GRAIN, effectiveDepth * 16);\n','                int weight = Math.min(CORRECTION_HISTORY_GRAIN, effectiveDepth * 16);\n                int before = correctionHistory[colorIdx][pawnKey];\n')
after('''                                correctionHistory[colorIdx][pawnKey] + corrError * weight));
''','                md.corrUpdate(colorIdx, pawnKey, corrError * weight, bestScore, ply, before, correctionHistory[colorIdx][pawnKey]);\n')
# root
r('        // Terminal only if the position has no legal moves at all;','        md.rootStart(depth);\n        // Terminal only if the position has no legal moves at all;')
r('            if (ACCT) acctRootMakes++;\n','            if (ACCT) acctRootMakes++;\n            md.into(0, move.pack(), false);\n')
r('''            if (instrumentationEnabled && fullWindowResearch) {
                if (score <= alpha) phase21RootAtOrBelowAlpha++;''','''            md.rootChild(move.pack(), score, alpha, beta);
            if (instrumentationEnabled && fullWindowResearch) {
                if (score <= alpha) phase21RootAtOrBelowAlpha++;''')
r('            if (score > bestScore || bestMove == null) {\n                bestScore = score;\n                bestMove = move;\n\n                pvTable[0][0]','            if (score > bestScore || bestMove == null) {\n                md.rootBest();\n                bestScore = score;\n                bestMove = move;\n\n                pvTable[0][0]')
r('        return new RootResult(bestMove, bestScore, buildPrincipalVariation(), false);\n','        if (bestMove != null) md.rootDone(bestMove.pack(), bestScore, rootAlpha, rootBeta);\n        return new RootResult(bestMove, bestScore, buildPrincipalVariation(), false);\n')
open(p,'w',newline='').write(t.replace('\n','\r\n') if crlf else t)
