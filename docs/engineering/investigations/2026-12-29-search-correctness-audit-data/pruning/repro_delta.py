exec(open('@WORK@/work/c4/uci.py').read())
FENS = ["k7/B5p1/2ppp3/3Qrn2/P5P1/5P1B/1Pq5/3R3K w - - 0 1",
        "k4B2/2p5/p7/1p1p4/2R2P2/P1P1rP1R/3QP1P1/2K2q2 w - - 0 1"]
for ev in ('Classical', 'NNUE'):
    for jvm in ((), ('-Dvex.off=q_delta',)):
        e = E(opts=[('EvalType', ev)], jvm=jvm)
        for f in FENS:
            row = []
            for d in (1, 2, 3, 4, 5, 6):
                out = e.go(f, 'depth %d' % d)
                t = [l for l in out if l.startswith('info depth')][-1].split()
                row.append('d%d %s %s %s' % (d, out[-1].split()[1], t[t.index('score') + 1], t[t.index('score') + 2]))
            print(ev, jvm[0] if jvm else 'default', f.split()[0], '|', '; '.join(row), flush=True)
        e.quit()
