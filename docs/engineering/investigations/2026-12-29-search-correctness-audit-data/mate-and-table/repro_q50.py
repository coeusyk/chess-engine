#!/usr/bin/env python3
# Reproduction on unmodified develop: quiescence ignores the fifty-move rule.
# run: @SHARED@/venv/bin/python repro_q50.py [Classical|NNUE]
import os, sys, subprocess, chess, chess.syzygy
SP='@WORK@'
tb=chess.syzygy.open_tablebase(SP+'/shared/tb/men34')
def after_wins(c):          # did the side that just moved keep a forced fifty-move-rule win (<=4 men)
    if c.is_checkmate(): return True
    if c.is_stalemate() or c.is_insufficient_material(): return False
    if c.halfmove_clock==0: return tb.probe_wdl(c)==-2
    if c.halfmove_clock>=100: return False
    for r in list(c.legal_moves):
        c.push(r); ok=mover_wins(c); c.pop()
        if not ok: return False
    return True
def mover_wins(c):
    if c.is_checkmate() or c.is_stalemate() or c.is_insufficient_material() or c.halfmove_clock>=100: return False
    if c.halfmove_clock==0: return tb.probe_wdl(c)==2
    for m in list(c.legal_moves):
        c.push(m); ok=after_wins(c); c.pop()
        if ok: return True
    return False
p=subprocess.Popen(['java','--add-modules','jdk.incubator.vector','-jar',SP+'/shared/jars/develop-7b347c2b.jar'],
                   stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1,env=env)
def cmd(s,until=None):
    p.stdin.write(s+'\n'); p.stdin.flush(); out=[]
    while until:
        l=p.stdout.readline().rstrip(); out.append(l)
        if l.startswith(until): return out
cmd('uci','uciok')
if len(sys.argv)>1: cmd('setoption name EvalType value '+sys.argv[1])
for line in open(SP+'/work/c1/out/find4.txt'):
    fen,fake,wins=eval(line)
    cmd('ucinewgame'); cmd('isready','readyok')
    out=cmd('position fen '+fen+'\ngo wtime 60000 btime 60000 winc 1000 binc 1000','bestmove')
    best=out[-1].split()[1]
    score=[l for l in out if ' score ' in l][-1].split(' score ')[1].split(' nodes')[0]
    b=chess.Board(fen)
    c=b.copy(); c.push_uci(best); d=b.copy(); d.push_uci(wins[0])
    print(f'{fen} | bestmove {best} score {score} | oracle: bestmove keeps win={after_wins(c)}, {wins[0]} keeps win={after_wins(d)}')
cmd('quit')
