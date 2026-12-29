import json,glob,collections,statistics,re
M=[json.loads(l) for f in glob.glob('out/r[cr]*.jsonl') for l in open(f)]
O={'1-0':1,'0-1':-1,'1/2-1/2':0}
C=[m for m in M if m['res']!='*']
print('completed',len(C),'reach<=5',sum(5 in m['reach'] for m in C))
for key in ('entryW','entry4W'):
    c=collections.Counter()
    for m in C:
        w=m[key]
        if w is None or w[0]!=w[1]: continue
        r=O[m['res']]; c['known']+=1
        if r==w[0]: c['equal']+=1; continue
        f=m['finalW']
        adj=m['reason'].endswith('by adjudication')
        if adj and f and f[0]==f[1]==w[0]: c['adjudication']+=1; c['adj_'+('drawn_resigned' if w[0]==0 else 'won_adjdraw')]+=1
        else: c['play']+=1; c['play_entry_'+('drawn' if w[0]==0 else 'won' if True else '')]+=1
    print(key,dict(c))
res=[m for m in M if m['reason'].endswith('by adjudication') and not m['reason'].startswith('Draw')]
print('resignations',len(res),'endmen>=8',sum(m['endmen']>=8 for m in res),'<=5',sum(m['endmen']<=5 for m in res))
# what each side reported at the end of wrongly resigned drawn positions
def sc(c):
    x=re.match(r'\s*([+-]?)(M?)(\d+(?:\.\d+)?)/',c or '')
    if not x: return None
    v=100.0 if x.group(2) else float(x.group(3)); return -v if x.group(1)=='-' else v
wrong=[m for m in res if m['endmen']<=5 and m['finalW'] is not None and m['finalW'][0]==0]
both=0; five=0
for m in wrong:
    loserwhite = m['res']=='0-1'
    last_white = not m['lastturn']
    cs=m['lastcoms']
    seq=[(last_white if (len(cs)-1-i)%2==0 else not last_white, sc(cs[i])) for i in range(len(cs))]
    L=[s for w,s in seq if w==loserwhite][-5:]; Wn=[s for w,s in seq if w!=loserwhite][-5:]
    l5=all(s is not None and s<=-4 for s in L); w5=all(s is not None and s>=4 for s in Wn)
    five+=l5; both+=l5 and w5
print('wrong resignations',len(wrong),'loser 5x<=-4',five,'winner also 5x>=+4',both)
