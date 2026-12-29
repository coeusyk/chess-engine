import chess, random, subprocess, sys
J='@SHARED@/jars/develop-7b347c2b.jar'
W='@WORK@/work/c4-verify'
random.seed(12345)
pos=[]
while len(pos)<6000:
    b=chess.Board()
    for ply in range(120):
        ms=list(b.legal_moves)
        if not ms: break
        caps=[m for m in ms if b.is_capture(m)]
        b.push(random.choice(caps) if caps and random.random()<0.25 else random.choice(ms))
        if ply>6 and ply%5==0 and any(b.is_capture(m) for m in b.legal_moves): pos.append(b.copy(stack=False))
lines=[]
for i,b in enumerate(pos):
    lines.append(f'o{i} {b.fen()}')
    lines.append(f'm{i} {b.mirror().fen()}')
out=subprocess.run(['java','--add-modules','jdk.incubator.vector','-cp',J+':'+W+'/cls','coeusyk.game.chess.core.search.V3'],input='\n'.join(lines)+'\n',capture_output=True,text=True)
if out.returncode or not out.stdout: print(out.returncode,out.stderr[-2000:]); sys.exit(1)
out=out.stdout.split('\n')
o={};m={}
def flip(u): return u[0]+str(9-int(u[1]))+u[2]+str(9-int(u[3]))
for l in out:
    if not l: continue
    i,u,f,v=l.split(); v=int(v)
    if i[0]=='o': o[(int(i[1:]),u,f)]=v
    else: m[(int(i[1:]),flip(u),f)]=v
assert set(o)==set(m), (len(set(o)^set(m)))
diff=[k for k in o if o[k]!=m[k]]
sign=[k for k in diff if (o[k]<0)!=(m[k]<0)]
print('capture pairs',len(o),'differ',len(diff),'sign (<0) differs',len(sign))
for k in sign[:6]: print(pos[k[0]].fen(),k[1],o[k],m[k])
