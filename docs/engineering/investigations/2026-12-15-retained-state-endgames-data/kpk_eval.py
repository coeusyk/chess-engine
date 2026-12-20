import json,collections,sys
R=[json.loads(l) for l in open(sys.argv[1])]
for kind in ('defend a draw','keep a win'):
    r=[x for x in R if x['kind']==kind]; w=[x for x in r if x['move']!=x['want']]
    print(f"{kind}: {len(w)} of {len(r)} wrong; median depth of wrong", sorted(x['depth'] for x in w)[len(w)//2] if w else None)
    q=lambda v:(v[0],v[len(v)//4],v[len(v)//2],v[3*len(v)//4],v[-1]) if v else None
    print('   scores when right',q(sorted(x['score'] for x in r if x not in w)),'when wrong',q(sorted(x['score'] for x in w)))
    for x in w[:4]: print('   ',x['fen'],'needs',x['want'],'played',x['move'],'depth',x['depth'],x['score'])
