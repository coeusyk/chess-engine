import json,glob,collections
mine=[json.loads(l) for f in sorted(glob.glob('out/r[cr]*.jsonl')) for l in open(f)]
def outc(res): return {'1-0':1,'0-1':-1,'1/2-1/2':0}.get(res)
c=collections.Counter()
for m in mine:
    for name,key,N in (('5','entryW','5'),('4','entry4W','4')):
        w=m[key]
        if w is None or m['res']=='*':
            if key=='entryW' and '5' in [str(x) for x in m['reach']] and m['res']!='*': c['unresolved5']+=1
            continue
        c[N,'known']+=1
        if w[0]!=w[1]: c[N,'amb']+=1; continue
        if outc(m['res'])!=w[0]: c[N,'differ']+=1
    if m['reason'].endswith('by adjudication') and m['finalW'] is not None:
        f=m['finalW'][0]
        kind='draw' if m['reason'].startswith('Draw') else 'resign'
        for N in (5,4):
            if m['endmen']<=N or (N==5):
                if m['endmen']>N: continue
                c[kind,N,'n']+=1
                if kind=='resign':
                    if f==0: c[kind,N,'drawn']+=1
                    elif f!=outc(m['res']): c[kind,N,'wrongside']+=1
                elif f!=0: c[kind,N,'notdrawn']+=1
for k,v in sorted(c.items(),key=str): print(k,v)
