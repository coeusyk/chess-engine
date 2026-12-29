# usage: check.py JSONL [mateout]   rows carry truth fen|wdl|dtz|name
import sys, json, collections
bad = []; stats = collections.Counter(); mates = []
for line in open(sys.argv[1]):
    r = json.loads(line); fen, w, z, name = r['row'].split('|')
    clock = int(fen.split()[4])
    claims = set()
    for d, k, v, pv in r['infos']:
        if k == 'cp' and abs(v) >= 99616: claims.add(('tb', 1 if v > 0 else -1, v))
        elif k == 'mate': claims.add(('mate', 1 if v > 0 else -1, v))
    stats['pos'] += 1
    if any(c[0] == 'tb' for c in claims): stats['tbclaim'] += 1
    if any(c[0] == 'mate' for c in claims): stats['mateclaim'] += 1
    for kind, sign, v in claims:
        if kind == 'mate': mates.append((fen, v, r['best']))
        if w == 'na': continue
        w_, z_ = int(w), int(z)
        if w_ != 2 * sign: bad.append((kind, v, w_, z_, fen, r['best']))
        elif abs(z_) + clock > 100: bad.append(('clock-' + kind, v, w_, z_, fen, r['best']))
print(dict(stats))
print('suspicious', len(bad))
for b in bad[:40]: print(b)
if len(sys.argv) > 2:
    with open(sys.argv[2], 'w') as fh:
        for fen, v, best in mates: fh.write(f'{fen}|{v}|{best}\n')
