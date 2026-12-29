# Independent text-level PGN split over ALL tracked PGN files (no python-chess parsing).
import gzip, re, subprocess, hashlib, collections, json
WT='@WORK@/wt/d'
files=[f for f in subprocess.check_output(['git','-C',WT,'ls-files','*.pgn','*.pgn.gz']).decode().split('\n') if f]
allg=[]
for f in files:
    raw=gzip.open(f'{WT}/{f}','rb').read() if f.endswith('.gz') else open(f'{WT}/{f}','rb').read()
    t=raw.decode('utf-8','replace').replace('\r','')
    chunks=[c for c in re.split(r'(?m)^(?=\[Event )',t) if c.startswith('[Event ')]
    for idx,c in enumerate(chunks):
        h=dict(re.findall(r'(?m)^\[(\w+) "(.*)"\]$',c))
        body=re.sub(r'(?m)^\[.*\]$','',c)
        coms=re.findall(r'\{([^}]*)\}',body)
        mv=re.sub(r'\{[^}]*\}',' ',body)
        toks=[x for x in mv.split() if not re.match(r'^\d+\.+$',x) and x not in ('1-0','0-1','1/2-1/2','*')]
        toks=[re.sub(r'^\d+\.+','',x) for x in toks]
        allg.append(dict(f=f,idx=idx+1,fen=h.get('FEN','start'),toks=toks,res=h.get('Result'),w=h.get('White'),b=h.get('Black'),
                         gst=h.get('GameStartTime'),coms=coms,date=h.get('Date'),rnd=h.get('Round'),term=h.get('Termination')))
print('files',len(files),'records',len(allg))
fx=[g for g in allg if g['f'].startswith('tools/tests/fixtures/match_validation')]
print('fixtures',len(fx))
g2=[g for g in allg if g not in fx] if False else [g for g in allg if not g['f'].startswith('tools/tests/fixtures/match_validation')]
g2.sort(key=lambda r:(0 if '/segments/' in r['f'] else 1,r['f'],r['idx']))
def H(x): return hashlib.sha1(json.dumps(x).encode()).hexdigest()
seen={};uniq=[]
for r in g2:
    k=H([r['fen'],r['toks'],r['coms'],r['w'],r['b'],r['res'],r['gst']])
    if k not in seen: seen[k]=r; uniq.append(r)
print('exact dups',len(g2)-len(uniq),'unique',len(uniq))
mk=collections.defaultdict(list)
for r in uniq: mk[H([r['fen'],r['toks'],r['res']])].append(r)
m=[v for v in mk.values() if len(v)>1]
print('same start+moves+result groups',len(m),'extra records',sum(len(v)-1 for v in m))
for v in m[:10]:
    print('  plies',len(v[0]['toks']),[(x['f'].split('investigations/')[-1],x['idx'],x['w'],x['b'],x['gst']) for x in v][:3])
# same GameStartTime+players+start (a re-saved or truncated copy of one game)
s=collections.defaultdict(list)
for r in uniq:
    if r['gst']: s[(r['gst'],r['fen'],r['w'],r['b'],r['rnd'])].append(r)
m2=[v for v in s.values() if len(v)>1]
print('same GameStartTime+start+players+round groups',len(m2),sum(len(v)-1 for v in m2))
print('no GameStartTime', sum(not r['gst'] for r in uniq))
# pgn and pgn.gz of same file
names=collections.Counter(f[:-3] if f.endswith('.gz') else f for f in files)
print('file stored both gz and plain',[k for k,v in names.items() if v>1])
json.dump([[r['f'],r['idx']] for r in uniq],open('out/uniq_keys.json','w'))
