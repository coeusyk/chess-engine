import sys, os, time, chess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uci import Engine, infos
W = '@WORK@/work/a-verify2'
T = '@SHARED@/tb'
ALL = T + '/men34:' + T + '/men5'
NET = '@REPO@/networks/empyrean-1/empyrean-1.nnue'
def show(tag, lines, n=6):
    print('##', tag)
    for l in lines[-n:]: print('  ', l[:200])
e = Engine(W + '/new.jar')
e.send('setoption name SyzygyPath value /nonexistent/x'); e.send('isready'); show('bad path', e.wait('readyok'))
e.send('setoption name SyzygyPath value ' + ALL); e.send('isready'); show('good path', e.wait('readyok'))
kq = 'position fen 8/8/8/4k3/8/8/8/R3K3 w - - 0 1'
e.send('setoption name MultiPV value 30')
show('multipv 30', e.go(kq, 'go depth 4'), 40)
e.send('setoption name MultiPV value 3')
show('searchmoves drawing only', e.go('position fen 8/8/8/4k3/8/8/8/R3K3 w - - 0 1', 'go depth 5 searchmoves a1a5 a1e1'), 4)
show('searchmoves illegal', e.go(kq, 'go depth 3 searchmoves a1h8'), 4)
show('go mate 1 on long win', e.go(kq, 'go mate 1 movetime 1500'), 3)
e.send('setoption name MultiPV value 1')
show('go nodes 1', e.go(kq, 'go nodes 1'), 3)
show('movetime 1', e.go(kq, 'go movetime 1'), 3)
e.send(kq); e.send('go infinite'); e.send('stop'); show('immediate stop', e.wait('bestmove'), 3)
e.send(kq); e.send('go ponder wtime 1000 btime 1000'); time.sleep(0.3); e.send('ponderhit'); show('ponder', e.wait('bestmove'), 3)
for name in ['setoption name SyzygyPath value ' + T + '/men34', 'setoption name Syzygy50MoveRule value false', 'setoption name SyzygyPath value <empty>', 'setoption name SyzygyPath value ' + ALL, 'setoption name Syzygy50MoveRule value true', 'setoption name SyzygyProbeDepth value 3', 'setoption name SyzygyProbeDepth value 1', 'setoption name SyzygyPath value', 'setoption name SyzygyPath value ' + ALL]:
    e.send('position fen 4k3/8/8/2q5/8/5PP1/2Q3K1/8 w - - 0 1'); e.send('go infinite'); time.sleep(0.15); e.send(name); e.send('stop'); e.send('isready')
    out = e.wait('readyok'); bm = [l for l in out if l.startswith('bestmove') or 'string' in l]
    print('##', name[15:60], bm)
e.send('setoption name Threads value 4')
for i in range(30):
    e.send('ucinewgame') if i % 3 == 0 else None
    fen = ['4k3/8/8/2q5/8/5PP1/2Q3K1/8 w - - 0 1', '8/2k5/8/3r4/8/2KP4/8/2R5 w - - 40 80', 'r3k3/8/8/8/8/8/5PPP/R3K2R w KQq - 0 1', '8/8/1k6/8/2pP4/8/1K6/2B2b2 b - d3 0 1'][i % 4]
    out = e.go('position fen ' + fen, 'go nodes 30000')
    bm = out[-1].split()[1]; assert chess.Move.from_uci(bm) in chess.Board(fen).legal_moves, (fen, bm)
    if any('Exception' in l for l in out): show('EXC', out)
print('## threads4 classical ok')
e.send('setoption name EvalType value NNUE'); e.send('setoption name EvalFile value ' + NET)
for i in range(30):
    fen = ['4k3/8/8/2q5/8/5PP1/2Q3K1/8 w - - 0 1', '8/2k5/8/3r4/8/2KP4/8/2R5 w - - 40 80', 'r3k3/8/8/8/8/8/5PPP/R3K2R w KQq - 0 1', '8/8/1k6/8/2pP4/8/1K6/2B2b2 b - d3 0 1', '2r3k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1'][i % 5]
    out = e.go('position fen ' + fen, 'go movetime 60')
    bm = out[-1].split()[1]; assert chess.Move.from_uci(bm) in chess.Board(fen).legal_moves, (fen, bm)
    if any('Exception' in l for l in out): show('EXC', out)
print('## threads4 nnue ok')
e.send('setoption name EvalType value Classical')
e.send('setoption name SyzygyOnline value true'); e.send('isready'); e.wait('readyok')
show('both probers, local wins', e.go(kq, 'go depth 4'), 3)
e.send(kq); e.send('go infinite'); time.sleep(0.2); e.send('quit')
show('quit during search', e.wait('bestmove'), 2)
print('exit', e.p.wait(10))
