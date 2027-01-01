import chess
from uci import *
fen='3r2k1/5ppp/8/8/8/8/q2Q1PPP/3R2K1 w - - 0 1'
b=chess.Board(fen); b.push_uci('d2d8'); print('d2d8 mate?',b.is_checkmate()); b.pop()
b.push_uci('d2a2'); b.push_uci('d8d1'); print('d2a2 d8d1 mate?',b.is_checkmate())
e=E(); e.cmd('uci','uciok')
for ev in ['Classical','NNUE']:
    e.send('setoption name EvalType value '+ev)
    for go in ['go nodes 1','go nodes 3','go nodes 4','go nodes 6','go nodes 8','go nodes 20','go movetime 1','go wtime 1 btime 1']:
        e.send('ucinewgame'); e.cmd('isready','readyok'); e.send('position fen '+fen)
        out=e.cmd(go,'bestmove'); sc=[l for l in out if ' score ' in l]
        print(ev,go,'|',sc[-1].split(' nodes')[0] if sc else None, sc[-1].split(' pv ')[-1] if sc else '', '|',out[-1])
e.quit()
