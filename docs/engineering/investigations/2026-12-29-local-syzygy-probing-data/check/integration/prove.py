# usage: prove.py MATESFILE REFJAR BUDGET
import sys, subprocess, collections
rows = [l.rstrip('\n').split('|') for l in open(sys.argv[1]) if l.strip()]
q = []
for fen, v, best in rows:
    v = int(v)
    q.append(('any' if v > 0 else 'mated') + f'\t{fen}\t\t-\t{abs(v)}')
p = subprocess.run(['java', '-Xmx1g', '-cp', sys.argv[2], '@WORK@/work/a-verify2/dev/tools/MateProver.java', sys.argv[3]],
                   input='\n'.join(q) + '\n', capture_output=True, text=True)
out = p.stdout.strip().split('\n')
st = collections.Counter()
for (fen, v, best), ans in zip(rows, out):
    f = ans.split('\t'); proved, refuted = int(f[0]), int(f[1])
    n = abs(int(v))
    if proved and proved <= n: st['proved'] += 1
    elif refuted >= n: st['REFUTED'] += 1; print('REFUTED', fen, v, best, ans[:80])
    else: st['unresolved'] += 1
print(dict(st), 'answers', len(out), p.stderr[-500:])
