import re, subprocess, sys, os
work = sys.argv[1]
keys = sys.argv[2:]
cp = open(os.path.join(work, "cp.txt")).read().strip()
classes = os.path.join(work, "trace") + ":" + os.path.join(work, "base") + ":" + cp
pos = open(os.path.join(work, "pos28.txt")).read().strip()


def run(off):
    props = ["-Dtrc.line=c4e2"] + ([f"-Dvex.off={off}"] if off else [])
    cmd = ["java", "--add-modules", "jdk.incubator.vector", *props, "-cp", classes, "coeusyk.game.chess.uci.UciApplication"]
    script = "\n".join(["uci", "setoption name Hash value 64", "setoption name Threads value 1", "setoption name OwnBook value false",
                        "setoption name EvalType value Classical", "ucinewgame", pos, "isready", "go depth 13", ""])
    import tempfile
    errf = tempfile.TemporaryFile(mode="w+")
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errf, text=True)
    p.stdin.write(script); p.stdin.flush()
    out = []
    for l in p.stdout:
        out.append(l.rstrip())
        if l.startswith("bestmove"):
            break
    p.stdin.write("quit\n"); p.stdin.flush()
    p.wait(timeout=10)
    errf.seek(0)
    err = errf.read()
    res = {}
    for l in out:
        m = re.match(r"info depth (1[123]) .*?score cp (-?\d+) .*? pv (\S+) (\S+)", l)
        if m:
            res[int(m.group(1))] = (int(m.group(2)), m.group(3), m.group(4))
    f8 = {}
    for l in err.splitlines():
        m = re.match(r"TRC i(1[123]) +MOVE mi=(\d+) idx=(\d+) f8b8 ord=(-?\d+)", l)
        if m:
            f8.setdefault(int(m.group(1)), {}).update(idx=int(m.group(3)), ord=int(m.group(4)))
        m = re.match(r"TRC i(1[123]) +LMR f8b8 table=(\d+) .*reduction=(\d+) childDepth=(\d+) reducedDepth=(\d+)", l)
        if m:
            f8.setdefault(int(m.group(1)), {}).update(red=int(m.group(3)), reducedDepth=int(m.group(5)))
        m = re.match(r"TRC i(1[123]) +LMR reduced result f8b8 score=(-?\d+) alpha=(-?\d+)", l)
        if m:
            f8.setdefault(int(m.group(1)), {}).update(red_score=int(m.group(2)), alpha=int(m.group(3)))
    return res, f8


for k in [None] + keys:
    res, f8 = run(k)
    line = f"off={k or 'none':12}"
    for d in (11, 12, 13):
        r = res.get(d)
        f = f8.get(d, {})
        line += f" | d{d}: " + (f"{r[0]:5} {r[1]}{'' if r[1]=='c4e2' else '(!)'} {r[2]}" if r else "n/a") + (f" f8b8 idx={f.get('idx')} red={f.get('red')} rd={f.get('reducedDepth')}" if f else " f8b8 n/a")
    print(line, flush=True)
