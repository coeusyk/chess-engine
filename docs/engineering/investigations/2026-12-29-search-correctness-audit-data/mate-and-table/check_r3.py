from uci import *
import chess
fen='6k1/5ppp/8/8/8/8/1r3PPP/Q5K1 w - - 98 80'
b=chess.Board(fen); print(b); 
for mv in ['a1a8']:
    b.push_uci(mv); print(mv,'clock',b.halfmove_clock,'replies',[m.uci() for m in b.legal_moves]); 
    for m in list(b.legal_moves):
        b.push(m); print('  ',m,'clock',b.halfmove_clock,'mate',b.is_checkmate(),'claim50',b.can_claim_fifty_moves()); b.pop()
    b.pop()
e=E(); e.cmd('uci','uciok')
for ev in ['Classical','NNUE']:
    e.send('setoption name EvalType value '+ev)
    for go in ['go depth 1','go depth 10','go movetime 300']:
        e.send('ucinewgame'); e.cmd('isready','readyok')
        e.send('position fen '+fen); out=e.cmd(go,'bestmove')
        print(ev,go,[l for l in out if ' score ' in l][-1][:200], out[-1])
e.quit()
SF=SP+'/shared/sf/stockfish/stockfish-ubuntu-x86-64-avx2'
s=E(cmdline=[SF]); s.cmd('uci','uciok')
for mv in ['a1a8','a1b2']:
    s.send('ucinewgame'); s.cmd('isready','readyok'); s.send('position fen '+fen)
    out=s.cmd('go nodes 2000000 searchmoves '+mv,'bestmove'); print('SF',mv,[l for l in out if ' score ' in l][-1][:160])
s.quit()
