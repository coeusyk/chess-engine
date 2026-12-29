import sys, time
sys.path.insert(0, '@WORK@/work/d/classify')
import vex
for ev in ('classical', 'empyrean'):
    e = vex.Vex(ev)
    fens = ['8/8/4k3/6RK/2r3P1/8/8/8 b - - 5 73', 'K7/Q5P1/4q3/8/8/1k6/8/8 w - - 71 95', '8/8/5pk1/8/8/4K3/8/8 b - - 1 81']
    e.search(fens[0], nodes=2000000, newgame=True)
    for f in fens:
        for n in (100000, 1000000):
            t = time.time(); r = e.search(f, nodes=n, newgame=True); dt = time.time() - t
            print(ev, f, n, r['move'], r['score_kind'], r['score'], r['depth'], r['seldepth'], r['nodes'], f'{dt:.3f}s', f'{n/dt:,.0f} nps(limit)')
    print(e.info, r['info'])
    e.close()
