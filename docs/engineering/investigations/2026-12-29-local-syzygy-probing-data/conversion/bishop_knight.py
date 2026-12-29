"""Play the 25 bishop and knight positions of the registered simple mates against the longest table defence.

Usage: python3 play.py ENGINE.jar SYZYGY_DIR POSITIONS.txt Classical|NNUE NODES OUT.txt [tables]

With "tables" the engine gets SYZYGY_DIR as SyzygyPath too. That needs the build of feat/local-syzygy-probing.
"""
import subprocess, sys
import chess, chess.syzygy
jar, tbdir, positions, evaluator, nodes, out = sys.argv[1:7]
tb = chess.syzygy.open_tablebase(tbdir)
p = subprocess.Popen(['java', '--add-modules', 'jdk.incubator.vector', '-jar', jar], stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
def send(line, until=None):
    p.stdin.write(line + '\n'); p.stdin.flush()
    while until:
        got = p.stdout.readline().rstrip()
        if got.startswith(until): return got
send('uci', 'uciok'); send('setoption name EvalType value ' + evaluator); send('setoption name Hash value 64')
send('setoption name OwnBook value false')
if sys.argv[7:] == ['tables']: send('setoption name SyzygyPath value ' + tbdir)
mates = 0; h = open(out, 'w')
def resistance(b, m):
    b.push(m)
    if b.is_insufficient_material() or b.is_stalemate(): k = (2, 0)
    else: k = (1 if tb.probe_wdl(b) == 0 else 0, abs(tb.probe_dtz(b)))
    b.pop(); return k
fens = open(positions).read().split('\n')
for fen in filter(None, fens):
    b = chess.Board(fen); hero = b.turn; moves = []; start = tb.probe_dtz(b)
    send('ucinewgame'); send('isready', 'readyok')
    while not b.is_game_over() and b.halfmove_clock < 100 and not b.is_repetition(3):
        if b.turn == hero:
            send('position fen ' + fen + (' moves ' + ' '.join(moves) if moves else ''))
            m = chess.Move.from_uci(send('go nodes ' + nodes, 'bestmove').split()[1])
        else: m = max(b.legal_moves, key=lambda m: resistance(b, m))
        moves.append(m.uci()); b.push(m)
    mates += b.is_checkmate()
    print(fen, 'dtz', start, 'mate' if b.is_checkmate() else 'no mate', 'plies', len(moves), 'defender king', chess.square_name(b.king(not hero)), file=h, flush=True)
print('mates', mates, 'of', len(list(filter(None, fens))), file=h); h.close(); send('quit')
