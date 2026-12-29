#!/usr/bin/env python3
"""Inventory of committed PGN files: games per file, header keys, Termination values,
final comment reasons, zero-move games. Text-level only (no replay)."""
import gzip, re, subprocess, sys, collections, hashlib, json
WT='@WORK@/wt/d'
files=subprocess.check_output(['git','-C',WT,'ls-files','*.pgn','*.pgn.gz']).decode().split('\n')
files=[f for f in files if f]
def read(f):
    b=open(f'{WT}/{f}','rb').read()
    if f.endswith('.gz'): b=gzip.decompress(b)
    return b.decode('utf-8','replace')
def split_games(t):
    games=[]; cur=[]; seen_moves=False
    for line in t.splitlines():
        if line.startswith('[Event '):
            if cur: games.append(cur)
            cur=[]
        cur.append(line)
    if cur: games.append(cur)
    return [g for g in games if any(l.startswith('[') for l in g)]
tot=0; term=collections.Counter(); reasons=collections.Counter(); keys=collections.Counter()
names=collections.Counter(); zero=collections.Counter(); perfile={}
for f in files:
    gs=split_games(read(f))
    perfile[f]=len(gs); tot+=len(gs)
    for g in gs:
        h={}; body=[]
        for l in g:
            m=re.match(r'\[(\w+) "(.*)"\]$',l)
            if m: h[m.group(1)]=m.group(2)
            else: body.append(l)
        body=' '.join(body)
        keys.update(h.keys())
        term[h.get('Termination','<none>')]+=1
        names[(h.get('White'),h.get('Black'))]+=1
        cms=re.findall(r'\{([^}]*)\}',body)
        last=''
        if cms:
            c=cms[-1].strip()
            m=re.search(r'(White|Black|Draw)[^,]*$',c)
            if m and re.search(r'mates|adjudication|Draw by|loses|wins|disconnect|stalls|illegal|forfeit|crash',c):
                last=c[m.start():]
        reasons[(h.get('Result'),last)]+=1
        stripped=re.sub(r'\{[^}]*\}',' ',body)
        stripped=re.sub(r'\d+\.(\.\.)?',' ',stripped)
        toks=[x for x in stripped.split() if x not in ('1-0','0-1','1/2-1/2','*')]
        if not toks: zero[f]+=1
print('files',len(files),'games',tot)
for f,n in perfile.items():
    if 'spsa-recovery' not in f and 'spsa-480' not in f: print(n,f)
for pre in ('spsa-recovery','spsa-480'):
    v=[n for f,n in perfile.items() if pre in f]
    print(pre,'files',len(v),'games',sum(v),'min',min(v),'max',max(v))
print('keys',dict(keys))
print('term',dict(term))
for k,v in sorted(reasons.items(),key=lambda x:-x[1]): print(v,k)
print('names',names.most_common(30))
print('zero-move',dict(zero))
