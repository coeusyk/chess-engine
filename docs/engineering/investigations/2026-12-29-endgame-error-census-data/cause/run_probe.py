"""run_probe.py LIMIT SHARD NSHARDS OUT.jsonl  : 5-man census errors through InteriorProbe (LIMIT 4 = interior probing with <=4-man tables, 0 = control)."""
import sys, json, subprocess, os
D = '@WORK@/work/d/classify'
limit, shard, n, outp = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
a = [d for d in json.load(open(D + '/a.json')) if d['men'] == 5 and d['keep']]
tasks = [(d, ev) for ev in ('classical', 'empyrean') for d in a]
if limit == '0':
    tasks = tasks[::17]
done = set()
try:
    done = {json.loads(l)['key'] for l in open(outp)}
except FileNotFoundError:
    pass
mine = [(d, ev) for i, (d, ev) in enumerate(tasks) if i % n == shard and f"a|{d['n']}|{ev}|200000" not in done]
env = dict(os.environ); env.pop('JAVA_TOOL_OPTIONS', None); env.pop('_JAVA_OPTIONS', None)
p = subprocess.Popen(['java', '-Xss8m', '-XX:+UseSerialGC', '-XX:CICompilerCount=2', '--add-modules', 'jdk.incubator.vector', '-cp',
                      '@SHARED@/jars/develop-7b347c2b.jar:' + D + '/jcls', 'coeusyk.game.chess.core.search.InteriorProbe',
                      limit, '@WORK@/wt/d/networks/empyrean-1/empyrean-1.nnue',
                      '@SHARED@/venv/bin/python', D + '/probe_server.py'],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
with open(outp, 'a') as out:
    for d, ev in mine:
        p.stdin.write('\t'.join([f"a|{d['n']}|{ev}|200000", ev, d['start'], ' '.join(d['moves']), '200000']) + '\n'); p.stdin.flush()
        line = p.stdout.readline()
        if not line.startswith('{'):
            raise RuntimeError('harness: ' + line)
        out.write(line); out.flush()
p.stdin.close(); p.wait()
