"""Compare labels (deepest evaluation, most nodes, first variation) of the Lichess export and its Hugging Face copy.
Usage: mirror_check.py PARTIAL.jsonl.zst SHARD.parquet MAX_ROWS   (needs pyarrow 21.0.0 and zstandard; the export may be truncated)"""
import sys, json, io, zstandard, pyarrow.parquet as pq
orig={}
with open(sys.argv[1],'rb') as f:
    r=io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f),encoding='utf-8')
    try:
        for l in r:
            d=json.loads(l); e=max(d['evals'],key=lambda e:(e['depth'],e['knodes'])); p=e['pvs'][0]; orig[d['fen']]=(p.get('cp'),p.get('mate'),p['line'].split()[0],e['depth'])
    except Exception as x: print('end of partial file',type(x).__name__)
print('original positions',len(orig)); print(list(orig.items())[:1])
same=diff=better=0; apart=[]; seen=set(); cur=None; first=[]
def close(fen,b):
    global same,diff,better
    o=orig.get(fen)
    if o is None or fen in seen: return
    seen.add(fen); m=(b[1],b[2],b[3],b[0][0])
    if m==o: same+=1
    else:
        diff+=1; better+=m[3]!=o[3]; apart.append(abs(m[0]-o[0]) if m[0] is not None and o[0] is not None else 9999)
        if len(first)<4: first.append((fen,o,m))
f=pq.ParquetFile(sys.argv[2]); n=0
for b in f.iter_batches(200000):
    for r in b.to_pylist():
        if r['fen']!=cur:
            if cur: close(cur,best)
            cur=r['fen']; best=((-1,-1),)
        k=(r['depth'],r['knodes'])
        if k>best[0]: best=(k,r['cp'],r['mate'],(r['line'] or '').split(' ')[0])
    n+=b.num_rows
    if n>=int(sys.argv[3]): break
print('rows read',n,'joined',len(seen),'same label, move and depth',same,'different',diff,'of which another depth',better); print('different labels within 25 cp',sum(x<=25 for x in apart),'over 100 cp or mate against score',sum(x>100 for x in apart)); print(*first,sep='\n')
