import re, statistics, pathlib
E = pathlib.Path(__file__).parent

def stats(v):
    return "min %.3f | median %.3f | max %.3f" % (min(v), statistics.median(v), max(v))

def kv(line):
    return {k.replace('-', '_'): float(x) for k, x in re.findall(r'(?<![/\w-])([\w-]+)=(-?\d+(?:\.\d+)?)', line)}

print("VEX develop 7b347c2b plus per-position print (tree identical), 31 bench positions, Hash 16")
for ev in ('classical', 'nnue'):
    for d in (9, 11, 13):
        rows, tot = [], None
        for l in open(E / ('vex-patched-%s-d%d.txt' % (ev, d))):
            if l.startswith('Node-accounting-position:'):
                lab = l.split()[1]
                if lab == 'total': tot = kv(l)
                else: rows.append(kv(l))
        assert len(rows) == 31
        conv = [r['moves'] / r['nodes'] for r in rows]
        calls = [(r['ab_entries'] + r['qnodes']) / r['nodes'] for r in rows]
        nulls = [(r['moves'] + r['null_makes']) / r['nodes'] for r in rows]
        print("%-9s d%-2d nodes=%d moves=%d suite moves/nodes=%.3f | per position %s" % (ev, d, tot['nodes'], tot['moves'], tot['moves']/tot['nodes'], stats(conv)))
        print("             (ab-entries+qnodes)/nodes [go nodes units]: suite %.3f | %s" % ((tot['ab_entries']+tot['qnodes'])/tot['nodes'], stats(calls)))
        if d == 13:
            print("             with null moves: suite %.3f | %s" % ((tot['moves']+tot['null_makes'])/tot['nodes'], stats(nulls)))
            print("             moves/(ab-entries+qnodes): suite %.3f" % (tot['moves']/(tot['ab_entries']+tot['qnodes'])))
            lo = min(range(31), key=lambda i: conv[i]); hi = max(range(31), key=lambda i: conv[i])
            print("             min at position %d, max at position %d" % (lo+1, hi+1))

print()
for name, f in (('SF 17.1 own bench (depth 13)', 'sf171-instr-bench13-default.txt'), ('SF 17.1 on Vex 31 (depth 13)', 'sf171-instr-vex31-d13.txt')):
    rows, tot = [], None
    for l in open(E / f):
        if l.startswith('ACCT total'): tot = kv(l)
        elif l.startswith('ACCT '): rows.append(kv(l))
    moves = lambda r: r['mainMoves'] + r['probcutMoves'] + r['qMoves']
    vexlike = lambda r: r['reachedMoveLoop'] - r['rootCalls']
    res = lambda r: (r['nodes'] - moves(r),
                     r['qCalls'] - r['horizonToQ'] - r['qFromRazor'] - r['probcutMoves'] - r['qMoves'],
                     r['mainCalls'] - r['rootCalls'] - r['childCalls'] - r['nullCalls'] - r['verifyCalls'] - r['excludedCalls'] - r['probcutCalls'],
                     r['mainCalls'] - r['horizonToQ'] - r['exitRep'] - r['exitDraw'] - r['exitMdp'] - r['exitTt'] - r['exitTb'] - r['exitRazor'] - r['exitFutility'] - r['exitNull'] - r['exitProbcut'] - r['reachedMoveLoop'])
    bad = sum(1 for r in rows if any(res(r)))
    print(name, "positions=%d nonzero-residual positions=%d total residuals=%s" % (len(rows), bad, res(tot)))
    nz = [r for r in rows if r['nodes'] > 0 and vexlike(r) > 0]
    print("   nodes=%d  probcut moves %.1f%%  q moves %.1f%%  null moves/nodes %.3f" % (tot['nodes'], 100*tot['probcutMoves']/tot['nodes'], 100*tot['qMoves']/tot['nodes'], tot['nullMoves']/tot['nodes']))
    print("   nodes per search call that reached the move loop (Vex-like count): suite %.3f | %s (n=%d)" % (tot['nodes']/vexlike(tot), stats([r['nodes']/vexlike(r) for r in nz]), len(nz)))
    print("   (search+qsearch calls)/nodes: suite %.3f | %s" % ((tot['mainCalls']+tot['qCalls'])/tot['nodes'], stats([(r['mainCalls']+r['qCalls'])/r['nodes'] for r in nz])))
    print("   illegal rejects/nodes %.3f  prunes before make/nodes %.3f (move-count pruning of quiets is not visible here)" % ((tot['illegalMain']+tot['illegalProbcut']+tot['illegalQ'])/tot['nodes'], (tot['prunedMain']+tot['prunedQ'])/tot['nodes']))

print()
rows = [kv(l) for l in open(E / 'c22k-instr-vex31-d13.txt') if l.startswith('ACCT')]
tot = {k: sum(r[k] for r in rows) for k in rows[0]}
vexlike = lambda r: r['reachedMoveLoop'] - r['rootCalls']
print("chess22k 1.14 on Vex 31 (go depth 13, its own depth meaning), positions=%d" % len(rows))
print("   nodes=%d  PV-extraction moves %.3f%%  q moves %.1f%%  null moves/nodes %.3f" % (tot['nodes'], 100*tot['pvMoves']/tot['nodes'], 100*tot['qMoves']/tot['nodes'], tot['nullMoves']/tot['nodes']))
print("   nodes per search call that reached the move loop (Vex-like count): suite %.3f | %s" % (tot['nodes']/vexlike(tot), stats([r['nodes']/vexlike(r) for r in rows])))
print("   (search+qsearch calls)/nodes: suite %.3f | %s" % ((tot['mainCalls']+tot['qCalls'])/tot['nodes'], stats([(r['mainCalls']+r['qCalls'])/r['nodes'] for r in rows])))
print("   illegal rejects/nodes %.3f  prunes before make/nodes %.3f" % ((tot['illegalMain']+tot['qIllegal'])/tot['nodes'], (tot['prunedLmp']+tot['prunedFutility']+tot['prunedSee']+tot['qPrunedFutility']+tot['qPrunedSee'])/tot['nodes']))
