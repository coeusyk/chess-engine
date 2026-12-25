"""trace.py events...   how far each unproven claim climbs, and what happens to table and correction entries on the way
fields: type search event fen ply depth score alpha beta futility capture late skipped searched direct_singular under_singular raw corrected iteration line root claim bound stored corr_before corr_after"""
import sys
from collections import Counter,defaultdict
climb=Counter(); stop=Counter(); src=0; corr=Counter(); tab=Counter(); top=[]; act=Counter()
for f in sys.argv[1:]:
    ev=[l.rstrip('\n').split('\t') for l in open(f)]
    S=[r for r in ev if r[0]=='S']; A=defaultdict(list); R=defaultdict(list)
    for r in ev:
        if r[0]=='A': A[r[2]].append(r)
        if r[0]=='R': R[r[2]].append(r)
    for s in S:
        src+=1; n=0; end='parent used it as an ordinary cut or bound without a row'
        chain=[]
        for a in A[s[2]]:
            chain.append(a)
            if a[21]=='1': n+=1
            else:
                end='absorbed by an ordinary score' if abs(int(a[6]))<99872 else 'became a bound without a mate claim'; break
        if R[s[2]]: end='reached a root move'
        climb[n]+=1; stop[end]+=1
        if s[24]!='-':
            b,c=int(s[24]),int(s[25]); corr['source nodes that updated']+=1; corr['to the cap from inside it']+=abs(b)<8192 and abs(c)==8192; corr['sign flipped']+=b*c<0; corr['already at the cap']+=b==c
        else: corr['no update (under singular)']+=1
        tab[s[22]]+=1
print('sources',src); print('ancestors that repeated the claim',sorted(climb.items())); print(dict(stop)); print('correction',dict(corr)); print('table',dict(tab))
