import json, collections
rows = json.load(open('a_rows.json'))
def cls(r, key='rho'):
    if r['v1'] == 'progress':
        return '1 not reproduced at 200k'
    if r['v10'] == 'progress':
        return '2 search: fixed at 2M'
    if r['v30'] is None:
        return '3 failing at 2M, no 6M search'
    if r['v30'] == 'progress':
        return '4 fixed only at 6M'
    e = r[key] is not None and r[key] < 0.1
    k = r['need'] > r['depth_best']
    return '5 evaluation+horizon' if e and k else '5 evaluation' if e else '5 horizon (exact knowledge)' if k else '5 undetermined'
for label, f in (('classical own errors', lambda r: r['ev'] == 'classical' and r['own']), ('empyrean own errors', lambda r: r['ev'] == 'empyrean' and r['own'])):
    S = [r for r in rows if f(r)]
    print(label, len(S))
    for key in ('rho', 'rhot'):
        c = collections.Counter(cls(r, key) for r in S); print('  ', key, sorted(c.items()))
    for r in S:
        if label.startswith('empyrean'):
            print('     ', r['n'], r['sig'], r['kind'], cls(r), cls(r, 'rhot'), 'margin', r.get('margin'), 'need', r['need'], 'depth', r['depth_best'])
for r in rows:
    r['class_primary'] = cls(r)
    r['class_secondary'] = cls(r, 'rhot')
import csv
with open('census_classification.tsv', 'w') as f:
    w = csv.DictWriter(f, ['n', 'ev', 'own', 'sig', 'men', 'kind', 'v1', 'v10', 'v30', 'class_primary', 'class_secondary', 'margin', 's_keep', 's_played', 'need', 'depth_best', 'seld_best', 'rho', 'rhot', 'changed'], delimiter='\t', extrasaction='ignore')
    w.writeheader(); w.writerows(rows)
# 10x instability of positions that were fine at 1x (the sample)
for ev in ('classical', 'empyrean'):
    S = [r for r in rows if r['ev'] == ev and r['v1'] == 'progress' and r['v10'] is not None]
    print(ev, '200k success sample re-searched at 2M:', len(S), 'still success', sum(r['v10'] == 'progress' for r in S))
S = [r for r in rows if r['sig'] in ('KPvK', 'KPvKP') and r['ev'] == 'classical']
print('KPvK/KPvKP not reproduced', sum(r['v1'] == 'progress' for r in S), 'of', len(S))
