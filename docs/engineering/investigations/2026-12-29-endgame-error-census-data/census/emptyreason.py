#!/usr/bin/env python3
"""Show the tail of games whose final comment carries no recognised ending reason."""
import gzip, re, subprocess, collections
exec(open('@WORK@/work/d/inventory.py').read().split("tot=0")[0])
out=collections.Counter(); shown=collections.Counter()
for f in files:
    for g in split_games(read(f)):
        h={}; body=[]
        for l in g:
            m=re.match(r'\[(\w+) "(.*)"\]$',l)
            if m: h[m.group(1)]=m.group(2)
            else: body.append(l)
        body=' '.join(body)
        cms=re.findall(r'\{([^}]*)\}',body)
        c=cms[-1] if cms else ''
        if re.search(r'mates|adjudication|Draw by',c): continue
        if not re.sub(r'\{[^}]*\}|\d+\.+|1-0|0-1|1/2-1/2|\*','',body).strip(): continue
        key=(f.split('/')[-2] if 'manual' not in f else 'manual', h.get('Result'), h.get('Termination','<none>'))
        out[key]+=1
        if shown[key[2]]<4:
            shown[key[2]]+=1
            print(f[-60:], h.get('Result'), h.get('Termination'), h.get('PlyCount'),'| tail:',body.strip()[-250:])
for k,v in out.most_common(): print(v,k)
