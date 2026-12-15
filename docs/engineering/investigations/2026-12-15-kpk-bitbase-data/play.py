"""Plays fresh king and pawn endings to the end against a Syzygy opponent. The engine converts wins and holds draws.

The opponent of a win resists longest (largest distance to zeroing after its move, promotion endings included), the opponent of a draw
keeps the most moves losing for the engine. A game ends by the rules of chess. Usage: python play.py SYZYGY_DIR JAR NODES [CLOCK] < positions"""
import random, sys, time, chess, chess.engine, chess.syzygy
tb, jar, nodes = chess.syzygy.open_tablebase(sys.argv[1]), sys.argv[2], int(sys.argv[3])
rng = random.Random(7); res = {}; slow = []; lost = []
def val(b):
    if b.is_checkmate(): return -2
    if b.is_stalemate() or b.is_insufficient_material(): return 0
    return tb.probe_wdl(b)
def traps(b):
    v = val(b); k = 0
    for m in list(b.legal_moves):
        b.push(m); k += val(b) > -v; b.pop()
    return k / max(1, b.legal_moves.count())
def reply(b, winning):
    best = []
    for m in b.legal_moves:
        z = b.is_zeroing(m); b.push(m)
        if b.is_game_over(): key = (-1, 0) if b.is_checkmate() else (9, 0)
        elif winning: key = (2 - (val(b) > 0) * 2, abs(tb.probe_dtz(b)))          # escape into a draw, then the longest way
        else: key = (val(b) < 0, traps(b))                                           # never throws the draw away, then the most traps
        b.pop(); best.append((key, rng.random(), m))
    return max(best)[2]
e = chess.engine.SimpleEngine.popen_uci(["java", "--add-modules", "jdk.incubator.vector", "-jar", jar], stderr=-3)
t0 = time.time()
for line in sys.stdin:
    name, fen, _ = line.rstrip("\n").split("\t"); kind = name.split("|")[0]; b = chess.Board(fen); me = b.turn; winning = "win" in kind; start = b.ply(); gid = object()
    kept = None  # outcome when the pawn ending was left
    over = lambda: b.is_game_over() or b.is_repetition(3) or b.halfmove_clock >= 100
    while not over():
        b.push(e.play(b, chess.engine.Limit(nodes=nodes), game=gid).move if b.turn == me else reply(b, winning))
        if kept is None and not (chess.popcount(b.occupied) == 3 and b.pawns):
            kept = b.is_checkmate() or b.turn != me and val(b) == -2 or b.turn == me and val(b) == 2
    o = b.outcome(); ok = (o is not None and o.winner == me) if winning else o is None or o.winner is None
    r = res.setdefault(kind, [0, 0, [], 0]); r[3] += bool(kept); r[0] += 1; r[1] += ok; r[2].append(b.ply() - start)
    if not ok:
        lost.append((name, fen, o.termination.name if o else 'repetition' if b.is_repetition(3) else 'fifty moves', b.ply() - start, 'final', b.board_fen(), 'clock', b.halfmove_clock))
e.quit()
for k, (n, ok, l, won) in sorted(res.items()): print(f"{k}: {ok} of {n} right at the end of the game, won after leaving the pawn ending {won}, game length median {sorted(l)[n//2]} longest {max(l)} half-moves")
print("failed", chr(10).join(map(str, lost[:60]))); print(f"{time.time()-t0:.0f} s")
