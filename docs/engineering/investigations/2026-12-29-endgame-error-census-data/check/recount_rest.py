"""Independent recount over a random third of the tracked PGN files (seed 7). Usage: recount.py SHARD NSHARDS OUT.jsonl"""
import chess, chess.pgn, chess.syzygy, gzip, io, json, random, re, subprocess, sys, collections
WT='@WORK@/wt/d'
D='@WORK@/work/d-verify'
files=sorted(f for f in subprocess.check_output(['git','-C',WT,'ls-files','*.pgn','*.pgn.gz']).decode().split('\n') if f)
files=[f for f in files if not f.startswith('tools/tests/fixtures/match_validation')]
pick=sorted(set(files)-set(random.Random(7).sample(files,len(files)//3)))
uniq={tuple(k) for k in json.load(open(D+'/out/uniq_keys.json'))}
tb=chess.syzygy.open_tablebase('@SHARED@/tb/men34'); tb.add_directory(D+'/sel26')
memo={}
def val(b):
    """exact value for side to move as (lo,hi), None if a table is missing"""
    k=(b.board_fen(),b.turn,b.ep_square,b.halfmove_clock)
    if k in memo: return memo[k]
    def f():
        if b.is_checkmate(): return (-1,-1)
        if b.is_stalemate() or b.is_insufficient_material() or b.halfmove_clock>=100: return (0,0)
        try:
            w=tb.probe_wdl(b)
            if -2<w<2: return (0,0)
            s=w//2; c=b.halfmove_clock
            if c==0: return (s,s)
            t=abs(tb.probe_dtz(b))+c
        except KeyError: return None
        if t<100: return (s,s)
        if t>100: return (0,0)
        lo=hi=-1
        for m in list(b.legal_moves):
            b.push(m); v=val(b); b.pop()
            if v is None: hi=1; continue
            lo=max(lo,-v[1]); hi=max(hi,-v[0])
        return (max(lo,min(s,0)),min(hi,max(s,0)))
    r=memo[k]=f(); return r
shard,n,out=int(sys.argv[1]),int(sys.argv[2]),open(sys.argv[3],'w')
gno=0
for f in pick:
    data=(gzip.open(f'{WT}/{f}','rt',errors='replace') if f.endswith('.gz') else open(f'{WT}/{f}',errors='replace')).read()
    fh=io.StringIO(data); idx=0
    while True:
        idx+=1; gno+=1
        if gno%n!=shard:
            if not chess.pgn.skip_game(fh): break
            continue
        g=chess.pgn.read_game(fh)
        if g is None: break
        if (f,idx) not in uniq: continue
        res=g.headers.get('Result')
        b=g.board(); boards=[]; moves=[]; coms=[]
        for node in g.mainline():
            moves.append(node.move); coms.append(' '.join(node.comments))
        reach={k:False for k in (7,6,5,4,3)}
        states=[]
        def snap():
            men=chess.popcount(b.occupied)
            for k in reach:
                if men<=k: reach[k]=True
            elig=men<=5 and not b.castling_rights
            v=val(b) if elig else None
            states.append([men,v,b.turn,elig,b.fen() if men<=12 else None,chess.syzygy.calc_key(b) if men<=7 else None])
        snap()
        for m in moves:
            b.push(m); snap()
        if moves and res=='1/2-1/2' and b.is_repetition(3) and not b.is_checkmate() and states[-1][3]:
            states[-1][1]=(0,0)
            p=states[-2]
            if p[1] is not None and p[1][1]<0: p[1]=(0,0)
        el=chk=0; errs=[]; elm=collections.Counter(); chm=collections.Counter()
        for i,m in enumerate(moves):
            a,c=states[i],states[i+1]
            if not a[3]: continue
            el+=1; elm[a[0]]+=1
            if a[1] is None or c[1] is None: continue
            chk+=1; chm[a[0]]+=1
            after=(-c[1][1],-c[1][0])
            if after[1]<a[1][0]: errs.append({'ply':i,'fen':a[4],'uci':m.uci(),'before':a[1][0],'after':after[1],'men':a[0]})
        first=next((s for s in states if s[1] is not None),None)
        first4=next((s for s in states if s[1] is not None and s[0]<=4),None)
        def W(s): return None if s is None else [s[1][0],s[1][1]] if s[2] else [-s[1][1],-s[1][0]]
        last=states[-1]
        m_=re.findall(r'(White wins by adjudication|Black wins by adjudication|Draw by adjudication|White mates|Black mates|Draw by [^,}]*)',coms[-1] if coms else '')
        out.write(json.dumps({'file':f,'idx':idx,'res':res,'reason':m_[-1] if m_ else '','reach':[k for k,x in reach.items() if x],'elig':el,'checked':chk,
          'elm':elm,'chm':chm,'errors':errs,'entryW':W(first),'entry4W':W(first4),'finalW':W(last) if last[1] is not None else None,'endmen':last[0],
          'endfen':b.fen(),'lastcoms':coms[-12:],'lastturn':b.turn,'plies':len(moves)})+'\n')
    print(f,flush=True) if shard==0 else None
