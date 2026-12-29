import sys
exec(open('@WORK@/work/c4/uci.py').read())
rows=[l.rstrip('\n').split('\t') for l in open('@WORK@/work/c4/sfq.tsv')]
def cl(x): return max(-1000,min(1000,int(x)))
worse=sorted((cl(r[4])-cl(r[7]),r) for r in rows if cl(r[4])-cl(r[7])<=-300)
e=E()
print('ok',flush=True)
print([l for l in e.opts if 'option' in l])
for d,r in worse:
    fen=r[8]
    res=[]
    for depth in (1,2,3):
        out=e.go(fen,'depth %d'%depth)
        info=[l for l in out if l.startswith('info') and ' score ' in l]
        t=info[-1].split()
        sc=t[t.index('score')+1]+' '+t[t.index('score')+2]
        res.append((depth,out[-1].split()[1],sc))
    print(flush=True,*[]) ; print(r[1],'harness prod',r[2],r[3],'sf',r[4],'off',r[5],'sf',r[7],'| jar',res,'|',fen,flush=True)
e.quit()
