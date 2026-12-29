import json, glob
def ranks(v):
    idx = sorted(range(len(v)), key=v.__getitem__); r = [0.0] * len(v); i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[idx[j + 1]] == v[idx[i]]:
            j += 1
        for k in range(i, j + 1):
            r[idx[k]] = (i + j) / 2
        i = j + 1
    return r
def spearman(a, b):
    ra, rb = ranks(a), ranks(b); n = len(a); ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = (sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb)) ** 0.5
    return num / den if den else float('nan')
res = {}
for f in glob.glob('rhot_s*.json'):
    res.update(json.load(open(f)))
out = {}
print('class\tn\tmedian_dtz\trho_classical\trho_empyrean\t(rho of static score from the winner with -|DTZ|; positive = rewards progress)')
for sig, v in sorted(res.items()):
    rows = v["rows"]; d = [-r[1] for r in rows]
    if len(rows) < 30:
        print(sig, len(rows), "too few"); continue
    a = spearman([r[2] for r in rows], d); b = spearman([r[3] for r in rows], d)
    med = sorted(r[1] for r in rows)[len(rows) // 2]
    out[sig] = {'n': len(rows), 'median_dtz': med, 'classical': a, 'empyrean': b}
    print(f'{sig}\t{len(rows)}\t{med}\t{a:+.3f}\t{b:+.3f}')
json.dump(out, open('rhot.json', 'w'), indent=1)
