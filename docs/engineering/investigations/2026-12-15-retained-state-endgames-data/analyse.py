"""Paired comparison of the four starting states on the moves of the pilot games (positions with at most seven pieces)."""
import collections,json,math,sys
keep=json.load(open('keep.json')); rows=collections.defaultdict(dict)
for l in open(sys.argv[1]):
    r=json.loads(l); rows[(r['id'],r['ply'])][r['state']]=r
S=('kept','tt_cleared','history_cleared','both_cleared')
def good(k,s): return rows[k][s]['move'] in keep[f'{k[0]}|{k[1]}']['keep']
use=[k for k in rows if f'{k[0]}|{k[1]}' in keep and len(rows[k])==4]
info=lambda k:keep[f'{k[0]}|{k[1]}']
groups={'all':use,'some move loses the outcome':[k for k in use if len(info(k)['keep'])<info(k)['legal']],
        'at most half keep it':[k for k in use if 2*len(info(k)['keep'])<=info(k)['legal']],'one move keeps it':[k for k in use if len(info(k)['keep'])==1]}
def sign(a,b):
    n=a+b; return 1.0 if n==0 else min(1.0,2*sum(math.comb(n,i) for i in range(min(a,b)+1))/2**n)
for g,ks in groups.items():
    print(f'{g}: {len(ks)} positions, errors',{s:sum(not good(k,s) for k in ks) for s in S},'| chance errors %.1f'%sum(1-len(info(k)['keep'])/info(k)['legal'] for k in ks))
for s in S[1:]:
    a=[k for k in use if not good(k,'kept') and good(k,s)]; b=[k for k in use if good(k,'kept') and not good(k,s)]
    print(f'kept vs {s}: only kept wrong {len(a)}, only {s} wrong {len(b)}, two-sided sign p {sign(len(a),len(b)):.3f}, different move {sum(rows[k]["kept"]["move"]!=rows[k][s]["move"] for k in use)}/{len(use)}')
played_wrong={k for k in use if not good(k,'kept')}
print('kept wrong at',sorted(played_wrong))
for k in sorted(use):
    w=[s for s in S if not good(k,s)]
    if w: print(k,info(k)['category'],f"{len(info(k)['keep'])}/{info(k)['legal']}",{s:(rows[k][s]['move'],rows[k][s]['score'],'ok' if good(k,s) else 'WRONG') for s in S})
