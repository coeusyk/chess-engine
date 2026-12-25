"""for each falsely refuted root move: its value at the same depth with the two rules off (searchmoves), against the alpha it was rejected at"""
import subprocess,re,sys
N=sys.argv[1]
for l in open('runs/false-root.tsv'):
    e,_,_,_,fen,mv,sc,a,b,it=l.rstrip('\n').split('\t')[:10]
    p=subprocess.Popen(['java','-Xmx600m','-XX:ActiveProcessorCount=2','--add-modules','jdk.incubator.vector','-Dvex.off=see_prune,futility','-jar','base.jar'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    vals=[]
    cmds=['uci','setoption name Hash value 64']+([f'setoption name EvalType value NNUE',f'setoption name EvalFile value {N}'] if e=='nnue' else [])
    p.stdin.write('\n'.join(cmds)+'\n'); p.stdin.flush()
    for d in (int(it),12):
        p.stdin.write(f'ucinewgame\nposition fen {fen}\ngo depth {d} searchmoves {mv}\n'); p.stdin.flush(); s=None
        for o in p.stdout:
            m=re.search(r'score (cp|mate) (-?\d+)',o); s=m.groups() if m else s
            if o.startswith('bestmove'): break
        vals.append(' '.join(s) if s else '-')
    p.stdin.write('quit\n'); p.stdin.flush(); p.wait()
    print(e,mv,'false',sc,'alpha',a,'it',it,'| rules off, same depth:',vals[0],'| depth 12:',vals[1],'|',fen)
