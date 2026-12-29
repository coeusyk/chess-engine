import sys, json, subprocess, os, chess, chess.syzygy
SP='@WORK@'
JAR=SP+'/shared/jars/develop-7b347c2b.jar'
PROVER=SP+'/wt/c1/tools/MateProver.java'
tb=chess.syzygy.open_tablebase(SP+'/shared/tb/men34')

def board_of(rec):
    b=chess.Board(rec['fen'])
    for m in rec['moves']: b.push_uci(m)
    return b

def tb_outcome(b):
    # exact-ish 50-move outcome for side to move on <=4 men: 1 win, 0 draw/cursed, -1 loss
    if chess.popcount(b.occupied)>4 or b.castling_rights: return None
    if b.is_checkmate(): return -1
    if b.is_stalemate() or b.is_insufficient_material(): return 0
    try:
        dtz=tb.probe_dtz(b)
    except Exception: return None
    if dtz==0: return 0
    c=b.halfmove_clock
    if abs(dtz)+c<=99: return 1 if dtz>0 else -1
    if abs(dtz)+c>101 or abs(dtz)>100: return 0
    return None  # boundary, leave to prover

def pv_check(rec,b):
    k=rec['mate']; pv=rec['pv']
    x=b.copy()
    want = 2*k-1 if k>0 else -2*k
    for i,m in enumerate(pv):
        mv=chess.Move.from_uci(m)
        if mv not in x.legal_moves: return 'illegal pv move %s at %d'%(m,i)
        if x.halfmove_clock>=100 or x.is_insufficient_material() or x.is_repetition(3): return 'pv continues after draw at %d (clock %d rep %s)'%(i,x.halfmove_clock,x.is_repetition(3))
        x.push(mv)
    if len(pv)>want: return 'pv longer than claim (%d > %d)'%(len(pv),want)
    if len(pv)==want and not x.is_checkmate(): return 'pv of claimed length does not end in mate'
    if x.is_checkmate() and len(pv)<want: return 'pv ends in mate sooner than claimed (%d < %d)'%(len(pv),want)
    return None

def prove(queries,budget):
    if not queries: return []
    inp=''.join('\t'.join(q)+'\n' for q in queries)
    out=subprocess.run(['java','-Xmx1g','-cp',JAR,PROVER,str(budget)],input=inp,capture_output=True,text=True,env=env,check=True).stdout.splitlines()
    return [tuple(map(int,l.split('\t')[:3])) for l in out]

def main(files,outp,budget=int(os.environ.get("PB","600000"))):
    recs=[]
    for fn in files:
        for l in open(fn):
            r=json.loads(l)
            if r.get('ILLEGAL'): print('ILLEGAL',r); continue
            recs.append(r)
    keys={}
    for r in recs:
        keys.setdefault((r['fen'],' '.join(r['moves']),r['mate']),[]).append(r)
    print('mate lines',len(recs),'unique claims',len(keys))
    q=[]; qk=[]; res={}
    for (fen,moves,k),rs in keys.items():
        b=board_of(rs[0])
        if k==0:
            res[(fen,moves,k)]='true' if b.is_checkmate() else 'FALSE'
            continue
        o=tb_outcome(b)
        if o is not None and o!=(1 if k>0 else -1):
            res[(fen,moves,k)]='FALSE(tb=%d)'%o; continue
        if abs(k)>40: res[(fen,moves,k)]='long(tb=%s)'%o; continue
        q.append(('any' if k>0 else 'mated',fen,moves,'-',str(abs(k)))); qk.append((fen,moves,k))
    print('prover queries',len(q),flush=True)
    ans=[]
    for i in range(0,len(q),200):
        ans+=prove(q[i:i+200],budget)
        print('proved batch',i+200,flush=True)
    for key,(proved,refuted,makes) in zip(qk,ans):
        k=abs(key[2])
        if proved: res[key]='true' if proved==k else 'true(shorter %d)'%proved
        elif refuted>=k: res[key]='FALSE(refuted)'
        else:
            o=tb_outcome(board_of(keys[key][0]))
            res[key]='unresolved(tb=%s,refuted=%d)'%(o,refuted)
    from collections import Counter
    c=Counter(v.split('(')[0]+('' if not v.startswith('FALSE') else '') for v in res.values())
    print('verdicts',dict(c))
    pvbad=[]
    for r in recs:
        key=(r['fen'],' '.join(r['moves']),r['mate'])
        e=pv_check(r,board_of(r))
        if e: pvbad.append((e,res[key],r))
    pc=Counter(e.split(' at ')[0].split(' (')[0] for e,_,_ in pvbad)
    print('pv problems',dict(pc))
    with open(outp,'w') as f:
        for key,v in res.items():
            if v.startswith('FALSE') or v.startswith('unresolved'):
                f.write(json.dumps(dict(verdict=v,rec=keys[key][0],n=len(keys[key]),finals=sum(x['last'] for x in keys[key])))+'\n')
        for e,v,r in pvbad:
            f.write(json.dumps(dict(pvproblem=e,verdict=v,rec=r))+'\n')

if __name__=='__main__':
    main(sys.argv[2:],sys.argv[1])
