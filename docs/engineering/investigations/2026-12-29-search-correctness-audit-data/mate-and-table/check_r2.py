from uci import *
import chess
SF=SP+'/shared/sf/stockfish/stockfish-ubuntu-x86-64-avx2'
e=E(cmdline=[SF]); e.cmd('uci','uciok')
e.send('setoption name SyzygyPath value '+SP+'/shared/tb/men34'); e.cmd('isready','readyok')
fen='8/8/8/3r2Q1/8/1K6/8/1k6 w - - 98 1'
for mv in ['g5g1','g5d5']:
    e.send('ucinewgame'); e.cmd('isready','readyok')
    e.send('position fen '+fen)
    out=e.cmd('go depth 20 searchmoves '+mv,'bestmove')
    last=[l for l in out if ' score ' in l][-1]
    print('SF',mv, last[:200])
e.quit()
b=chess.Board(fen); b.push_uci('g5g1')
print('after g5g1 clock',b.halfmove_clock,'check',b.is_check(),'replies',[b.san(m) for m in b.legal_moves])
for m in list(b.legal_moves):
    b.push(m); print(' after',m,'clock',b.halfmove_clock,'mate?',b.is_checkmate(),'claim50',b.can_claim_fifty_moves(),'fen',b.fen()); b.pop()
