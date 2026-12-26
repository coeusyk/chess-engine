import sys
src,dst,m=sys.argv[1:4]; t=open(src).read()
M={
'forget-last':('                moveCount = skippedCount;\n','                moveCount = Math.max(1, skippedCount - 1);\n'),
'ignore-empty':('(bestScore == -INF ? alpha : bestScore) <= -(MATE_SCORE','bestScore != -INF && bestScore <= -(MATE_SCORE'),
'whole-node':('                moves[skippedCount++] = move;\n                moveIndex++;\n','                skippedCount++;\n                moveIndex++;\n'),
'store-on-abort':('                return bestScore == -INF ? alpha : bestScore;\n            }\n\n            if (score > bestScore)','                if (searchingSkipped) transpositionTable.store(zobrist, bestMove, effectiveDepth, scoreToTT(bestScore, ply), TTBound.UPPER_BOUND);\n                return bestScore == -INF ? alpha : bestScore;\n            }\n\n            if (score > bestScore)'),
'no-restore-on-abort':('            evaluator.onUnmake();\n            board.unmakeMove();\n            moveIndex++;\n','            if (aborted && searchingSkipped) return alpha;\n            evaluator.onUnmake();\n            board.unmakeMove();\n            moveIndex++;\n'),
'futility-only':('                moves[skippedCount++] = move;\n                moveIndex++;\n                continue;\n            }\n\n            if (isQuiet) {','                moveIndex++;\n                continue;\n            }\n\n            if (isQuiet) {'),
}
if m!='none':
    a,b=M[m]
    n=t.count(a); assert n==(2 if m=='whole-node' else 1),(m,n)
    t=t.replace(a,b)
    if m=='whole-node': t=t.replace('                moveCount = skippedCount;\n','')
open(dst,'w').write(t)
