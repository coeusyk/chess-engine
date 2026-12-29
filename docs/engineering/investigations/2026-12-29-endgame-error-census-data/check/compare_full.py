import json, glob, collections
D='@WORK@/work/d'
V='@WORK@/work/d-verify'
mine=[json.loads(l) for f in sorted(glob.glob(V+'/out/r[cr]*.jsonl')) for l in open(f)]
uq=[json.loads(l) for l in open(D+'/unique.jsonl')]
p2={}; 
for f in glob.glob(D+'/pass2/s*.jsonl'):
    for l in open(f):
        r=json.loads(l)
        if 'tables5' in r: tables=r['tables5']; continue
        p2[r['gi']]=r
print('their tables', len(tables))
files={m['file'] for m in mine}
th={(g['file'],g['idx']):(g,p2.get(i)) for i,g in enumerate(uq) if g['file'] in files}
print('files',len(files),'my games',len(mine),'their games in same files',len(th),'key mismatch',len({(m['file'],m['idx']) for m in mine}^set(th)))
a=collections.Counter(); b=collections.Counter(); diff=collections.Counter()
myerr=set(); therr=set()
for m in mine:
    g,r=th[(m['file'],m['idx'])]
    comp=g['headers'].get('Result')!='*'
    for k in (7,6,5,4,3):
        a[f'reach<={k}']+=k in m['reach']; b[f'reach<={k}']+=str(k) in g['entries']
    el=sum(r['el'].values()) if r else 0; ch=sum(r['checked'].values()) if r else 0
    a['elig']+=m['elig']; b['elig']+=el; a['checked']+=m['checked']; b['checked']+=ch
    for k in '345':
        a['elig'+k]+=m['elm'].get(k,0); a['chk'+k]+=m['chm'].get(k,0)
        b['elig'+k]+=r['el'].get(k,0) if r else 0; b['chk'+k]+=r['checked'].get(k,0) if r else 0
    a['errors']+=len(m['errors']); b['errors']+=len(r['errors']) if r else 0
    for e in m['errors']:
        myerr.add((m['file'],m['idx'],e['ply'],e['uci'],e['before'],e['after']))
    if r:
        for e in r['errors']:
            therr.add((m['file'],m['idx'],e['ply'],e['uci'],e['before'][0],e['after'][1]))
for k in a: print(f'{k:10s} mine {a[k]:8d} theirs {b[k]:8d}', '' if a[k]==b[k] else 'DIFF')
print('error set: mine only',len(myerr-therr),'theirs only',len(therr-myerr))
for e in list(myerr-therr)[:5]+list(therr-myerr)[:5]: print(e)
