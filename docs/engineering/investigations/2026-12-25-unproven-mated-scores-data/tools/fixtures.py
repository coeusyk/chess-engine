"""fixtures.py out.tsv   one row per distinct recorded node that a fresh Searcher reproduces; verdicts from MateProof (legal moves only)"""
import sys
from collections import Counter
rows=lambda p:[l.rstrip('\n').split('\t') for l in open(p)]
proof={(r[0],int(r[2])):(r[3],r[4]) for r in rows('runs/e1-proof.tsv')}
out=[]; seen=set(); c=Counter()
for ev,name in(('classical','CLASSICAL'),('nnue','EMPYREAN_1')):
    for fen,d,ply,a,b,it,rec,now,off,fut,cap in rows(f'runs/e1-replay-{ev}.tsv'):
        k=100000+int(rec)-int(ply); v,dfn=proof[(fen,k)]
        rule='FUTILITY' if cap=='0' else 'LOSING_CAPTURE' if fut=='0' else 'BOTH'
        if rec!=now: c[name,'not reproduced on a fresh searcher',v]+=1; continue
        key=(name,fen,d,ply,a,b,it)
        if key in seen: c[name,'repeat of a row']+=1; continue
        seen.add(key); c[name,rule,v,'mated window' if int(a)<=-99872 else 'ordinary']+=1
        if v=='FALSE' and int(off)<=-99872: print('still mated with the rules off:',fen,rec,off)
        out.append([name,rule,'REFUTED' if v=='FALSE' else 'PROVEN',rec,str(k),d,ply,a,b,it,fen,dfn or '-'])
# the one node of the deeper run (mating sample, 1,000,000 nodes) where every legal move was skipped in a mated window; alpha is a mate at ply 9
out.append(['CLASSICAL','EVERY_MOVE','REFUTED','-99991','-3','1','12','-99991','-99990','11','rBk5/P3P3/1PK5/8/8/8/8/8 b - - 2 56','a8b8 a8a7'])
out.sort(key=lambda r:(r[0],r[1],r[2],r[10],r[6]))
open(sys.argv[1],'w').write('evaluator\trule\tverdict\tscore\tplies_to_mate\tdepth\tply\talpha\tbeta\titeration\tfen\tdefences\n'+''.join('\t'.join(r)+'\n' for r in out))
for k,v in sorted(c.items(),key=str): print(v,k)
print(len(out),'rows')
