import json, collections, csv
rows = json.load(open('a_rows.json'))
cl = {(int(r['n']), r['ev']): r for r in csv.DictReader(open('census_classification.tsv'), delimiter='\t')}
for r in rows:
    r['cp'] = cl[(r['n'], r['ev'])]['class_primary']; r['cs'] = cl[(r['n'], r['ev'])]['class_secondary']
for orig in ('classical', 'empyrean'):
    for ev in ('classical', 'empyrean'):
        S = [r for r in rows if r['orig'] == orig and r['ev'] == ev]
        f1 = sum(r['v1'] != 'progress' for r in S); d = [r for r in S if r['kind'] == 'drawn']
        ms = sorted(r['margin'] for r in d)
        print(f'errors made by {orig} (n={len(S)}), searched with {ev}: fails at 200k {f1} ({100*f1/len(S):.0f}%); drawn n={len(d)} margin median {ms[len(ms)//2]} within 12cp {sum(abs(x)<=12 for x in ms)}')
for orig in ('classical', 'empyrean'):
    for label, key in (('builds v0.8.0+', 'recent_08'), ('builds with KPK and bare-king rule', 'recent_knowledge')):
        S = [r for r in rows if r['ev'] == orig and r['orig'] == orig and r[key]]
        print(orig, label, len(S), sorted(collections.Counter(r['cp'] for r in S).items()))
    S = [r for r in rows if r['ev'] == orig and r['orig'] == orig]
    for kind in ('won', 'drawn'):
        T = [r for r in S if r['kind'] == kind]
        print(orig, kind, len(T), sorted(collections.Counter(r['cp'] for r in T).items()))
    for sig in ('KRPvKR', 'KQPvKQ', 'KRvKN', 'KRvKB'):
        T = [r for r in S if r['sig'] == sig]
        print(orig, sig, len(T), sorted(collections.Counter(r['cp'] for r in T).items()))
    for men in (3, 4, 5):
        T = [r for r in S if r['men'] == men]
        print(orig, f'{men} men', len(T), sorted(collections.Counter(r['cp'] for r in T).items()))
