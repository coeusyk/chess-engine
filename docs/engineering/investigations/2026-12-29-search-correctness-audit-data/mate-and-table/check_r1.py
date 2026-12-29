from uci import *
e=E()
o=e.cmd('uci','uciok'); print('\n'.join(l for l in o if 'option' in l))
for ev in ['Classical','NNUE']:
    e.send('setoption name EvalType value '+ev)
    for go in ['go depth 1','go depth 12','go wtime 60000 btime 60000 winc 1000 binc 1000','go movetime 500']:
        e.send('ucinewgame'); e.cmd('isready','readyok')
        e.send('position fen 8/8/8/3r2Q1/8/1K6/8/1k6 w - - 98 1')
        out=e.cmd(go,'bestmove')
        print(ev,go,'->',[l for l in out if ' score ' in l][-1:], out[-1])
e.quit()
