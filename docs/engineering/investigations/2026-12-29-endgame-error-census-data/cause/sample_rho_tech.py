"""sample_rho.py SHARD NSHARDS OUT.json : per material class, 2,000 random won positions (stronger side to move and winning,
clock 0, both colours), |DTZ| and static scores (Classical, Empyrean I) from the winner's side. Seed fixed per class."""
import sys, json, random, chess, subprocess, os
sys.path.insert(0, '@WORK@/work/d/classify')
import exact
CLASSES = ['KRPvKR', 'KQPvKQ', 'KRvKN', 'KRvKB', 'KPvK', 'KRNvKR', 'KRBvKR', 'KPvKP', 'KBNvK', 'KNNvKP', 'KBPvK', 'KBNvKN', 'KPPvK', 'KBPvKP',
           'KQvKR', 'KQvKP', 'KRvKP', 'KQPvK', 'KBBvK', 'KQvK']
N = 1000
MINDTZ = 11
shard, ns, outp = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
res = {}
for ci, sig in enumerate(CLASSES):
    if ci % ns != shard:
        continue
    strong, weak = sig.split('v')
    rng = random.Random(20261328 + ci)
    rows, tried = [], 0
    seen_t = __import__('time').time()
    while len(rows) < N and tried < 600 * N and __import__('time').time() - seen_t < 55:
        tried += 1
        white_strong = rng.random() < 0.5
        pieces = [(p, white_strong) for p in strong] + [(p, not white_strong) for p in weak]
        b = chess.Board(None)
        sq = rng.sample(range(64), len(pieces))
        ok = True
        for s, (p, w) in zip(sq, pieces):
            if p == 'P' and chess.square_rank(s) in (0, 7):
                ok = False; break
            b.set_piece_at(s, chess.Piece.from_symbol(p if w else p.lower()))
        if not ok:
            continue
        b.turn = white_strong
        if not b.is_valid() or b.is_game_over():
            continue
        if strong.count('B') == 2 and len({(chess.square_file(s) + chess.square_rank(s)) % 2 for s in b.pieces(chess.BISHOP, white_strong)}) < 2:
            continue
        try:
            if exact.tb.probe_wdl(b) != 2 or abs(exact.tb.probe_dtz(b)) < MINDTZ:
                continue
            d = abs(exact.tb.probe_dtz(b))
        except (KeyError, chess.syzygy.MissingTableError):
            continue
        rows.append((b.fen(), d))
    env = dict(os.environ); env.pop('JAVA_TOOL_OPTIONS', None); env.pop('_JAVA_OPTIONS', None)
    p = subprocess.run(['java', '-XX:+UseSerialGC', '-XX:CICompilerCount=2', '--add-modules', 'jdk.incubator.vector', '-cp',
                        '@SHARED@/jars/develop-7b347c2b.jar',
                        '@WORK@/work/d/classify/StaticScores.java',
                        '@WORK@/wt/d/networks/empyrean-1/empyrean-1.nnue'],
                       input=''.join(f + '\n' for f, _ in rows), capture_output=True, text=True, env=env, check=True)
    scores = [list(map(int, l.split('\t'))) for l in p.stdout.split('\n') if l.strip()]
    assert len(scores) == len(rows), (sig, len(scores), len(rows), p.stderr[-500:])
    res[sig] = {'n': len(rows), 'tried': tried, 'rows': [(f, d, s[0], s[1]) for (f, d), s in zip(rows, scores)]}
    print(sig, len(rows), tried, flush=True)
json.dump(res, open(outp, 'w'))
