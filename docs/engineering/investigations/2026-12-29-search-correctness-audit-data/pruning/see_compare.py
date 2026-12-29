import chess, sys, time
exec(open('@WORK@/work/c4/see_ref.py').read().replace("if __name__ == '__main__':", 'if False:'))
lines = open(sys.argv[1]).read().splitlines()
limit = float(sys.argv[2]); t0 = time.time()
n = rule_diff = 0; mm_sign = asym = asym_sign = 0; examples = []; aex = []; mex = []
pairs = 0
for i in range(0, len(lines), 2):
    if time.time() - t0 > limit: break
    vals = []
    for ln in (lines[i], lines[i + 1]):
        fen, _, rest = ln.partition('\t')
        d = dict(x.split('=') for x in rest.split())
        vals.append((fen, d))
    b = chess.Board(vals[0][0])
    bm = chess.Board(vals[1][0])
    for u, v in vals[0][1].items():
        mv = chess.Move.from_uci(u)
        mir = chess.Move(chess.square_mirror(mv.from_square), chess.square_mirror(mv.to_square), mv.promotion)
        for bb, mm, val in ((b, mv, int(v)), (bm, mir, int(vals[1][1][mir.uci()]))):
            r = see(bb, mm, rule)
            n += 1
            if r != val:
                rule_diff += 1
                if len(examples) < 5: examples.append((bb.fen(), mm.uci(), 'java', val, 'ref', r))
        pairs += 1
        w = int(vals[1][1][mir.uci()])
        if w != int(v):
            asym += 1
            if (w < 0) != (int(v) < 0):
                asym_sign += 1
                if len(aex) < 8: aex.append((b.fen(), u, int(v), w, see(b, mv, minimax)))
    i += 2
print('positions', i // 2, 'evaluations', n, 'java-vs-documented-rule differences', rule_diff)
print('capture pairs', pairs, 'colour asymmetric values', asym, 'of them sign flips', asym_sign)
for e in examples: print('RULE', e)
for e in aex: print('ASYM', e)
