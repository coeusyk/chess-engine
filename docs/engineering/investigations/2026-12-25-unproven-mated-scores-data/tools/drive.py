"""drive.py OUT IN NODES EVAL -- java command...   one line per position; same calls as the original driver (python-chess, new game each)"""
import sys,chess,chess.engine
c=sys.argv.index('--'); out,inp,nodes,ev=sys.argv[1:c]; cmd=sys.argv[c+1:]
rows=[l.rstrip('\n').split('\t') for l in open(inp) if l.strip()]
e=chess.engine.SimpleEngine.popen_uci(cmd,timeout=600.0)
o={'Hash':64,'Threads':1}
if ev!='classical': o['EvalType']='NNUE'
if ev not in('classical','nnue'): o['EvalFile']=ev
e.configure(o)
with open(out,'w') as f:
    for i,r in enumerate(rows):
        b=chess.Board(r[0])
        if b.is_game_over(): continue
        info=e.analyse(b,chess.engine.Limit(nodes=int(nodes)),game=object())
        if info.get('score') is None: continue   # one legal move: the engine answers at once without a score, as in the original driver
        p=info['score'].pov(b.turn); st,sv=('mate',p.mate()) if p.is_mate() else ('cp',p.score()); pv=info.get('pv',[])
        f.write('\t'.join(str(x) for x in (i,r[0],st,sv,info.get('depth'),info.get('nodes'),pv[0].uci() if pv else '-',' '.join(m.uci() for m in pv[:12])))+'\n'); f.flush()
e.quit()
