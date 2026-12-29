import json, glob, sys
exec(open('rho.py').read().split("res = {}")[0])
res = {}
for f in glob.glob('rhox/s*.json'):
    res.update(json.load(open(f)))
out = {}
print('class\tn\trho_cl_all\trho_em_all\tn_dtz>=11\trho_cl_dtz11\trho_em_dtz11')
for sig, v in sorted(res.items()):
    rows = v['rows']; t = [r for r in rows if r[1] >= 11]
    f = lambda R, i: spearman([r[i] for r in R], [-r[1] for r in R]) if len(R) > 30 else float('nan')
    out[sig] = {'classical': f(rows, 2), 'empyrean': f(rows, 3), 'n_tech': len(t), 'classical_tech': f(t, 2), 'empyrean_tech': f(t, 3)}
    o = out[sig]; print(f"{sig}\t{len(rows)}\t{o['classical']:+.3f}\t{o['empyrean']:+.3f}\t{len(t)}\t{o['classical_tech']:+.3f}\t{o['empyrean_tech']:+.3f}")
json.dump(out, open('rhox.json', 'w'), indent=1)
