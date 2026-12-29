import sys, csv, re, json, statistics, random, chess
sys.path.insert(0, '@WORK@/work/d/classify')
import vex
rows = list(csv.DictReader(open('@WORK@/work/d/out/errors.tsv'), delimiter='\t'))
random.seed(1); s = random.sample([r for r in rows if r['mover_engine']], 150)
e = vex.Vex('classical'); e.search(s[0]['fen'], nodes=1000000, newgame=True)
out = {n: [] for n in (50000, 100000, 200000)}
for r in s:
    m = re.search(r'/(\d+) ([\d.]+)s', r['mover_comment']); d = int(m.group(1))
    for n in out:
        x = e.search(r['fen'], nodes=n, newgame=True)
        out[n].append((x['depth'] - d if x['depth'] else None))
for n, v in out.items():
    v = [a for a in v if a is not None]
    print(n, 'median depth difference (mine - recorded)', statistics.median(v), 'mean', round(statistics.mean(v), 2), statistics.quantiles(v))
e.close()
