"""deopt.py FOLDER RUNS   which traps discard the compiled alphaBeta during the bench, per build and bench position.

FOLDER holds develop-722c336a.jar, mate-verify.jar and empyrean-1.nnue. Each run is a fresh JVM: --bench with Empyrean I and
-XX:+LogCompilation. Counts events and takes no time as a result. Writes FOLDER/deopt.tsv (one line per trap in a compiled
alphaBeta: build, run, bench position, method and bytecode index of the innermost frame, bytecode index in alphaBeta, reason, action).
A position is the one whose result line came out next, so an event just before the end of a position can be off by one."""
import re
import subprocess
import sys
import time

folder, runs = sys.argv[1].rstrip('/') + '/', int(sys.argv[2])
rows = []
for run in range(runs):
    for build, jar in (('develop', 'develop-722c336a.jar'), ('correction', 'mate-verify.jar')):
        log = f'{folder}log-{build}-{run}.xml'
        p = subprocess.Popen(['java', '--add-modules', 'jdk.incubator.vector', '-XX:+UnlockDiagnosticVMOptions', '-XX:+LogCompilation',
                              '-XX:LogFile=' + log, '-jar', folder + jar, '--bench', '--eval-type', 'NNUE', '--eval-file', folder + 'empyrean-1.nnue'],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        start, ends, total = time.monotonic(), [], None
        for line in p.stdout:
            if m := re.match(r'\s*(\d+)/31\s+nodes=', line):
                ends.append((int(m[1]), time.monotonic() - start))
            if m := re.match(r'Nodes searched: (\d+)', line):
                total = m[1]
        assert p.wait() == 0 and len(ends) == 31
        text = open(log, errors='replace').read()
        mine = set(re.findall(r"<nmethod compile_id='(\d+)'[^>]*?method='coeusyk\.game\.chess\.core\.search\.Searcher alphaBeta ", text))
        for m in re.finditer(r"<uncommon_trap thread='\d+' reason='([^']*)' action='([^']*)'[^>]*?compile_id='(\d+)'[^>]*?stamp='([\d.]+)'[^>]*>(.*?)</uncommon_trap>", text, re.S):
            if m[3] not in mine:
                continue
            frames = re.findall(r"<jvms bci='(\d+)' method='(\S+) (\S+) ", m[5])
            position = next((n for n, t in ends if float(m[4]) <= t), 31)
            outer = next((b for b, c, name in frames if name == 'alphaBeta'), '')
            rows.append((build, run, position, f"{frames[0][1].split('.')[-1]}.{frames[0][2]}", frames[0][0], outer, m[1], m[2]))
        print(build, run, 'nodes', total, 'compiled versions of alphaBeta', len(mine), 'traps', sum(r[:2] == (build, run) for r in rows))
with open(folder + 'deopt.tsv', 'w') as f:
    f.write('build\trun\tposition\tmethod\tbci\talphaBeta_bci\treason\taction\n')
    f.writelines('\t'.join(map(str, r)) + '\n' for r in rows)
for build in ('develop', 'correction'):
    seen = {}
    for r in rows:
        if r[0] == build and r[2] > 2 and r[7] == 'reinterpret':
            seen.setdefault((r[3], r[4]), {}).setdefault(r[2], set()).add(r[1])
    print(build, 'traps that discard alphaBeta after position 2: method, bytecode index, {position: number of runs}')
    for k, v in sorted(seen.items(), key=lambda x: min(x[1])):
        print('   ', *k, {a: len(b) for a, b in sorted(v.items())})
