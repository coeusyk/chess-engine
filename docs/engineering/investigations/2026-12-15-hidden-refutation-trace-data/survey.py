#!/usr/bin/env python3
"""Survey driver (scratch). usage: survey.py WORKDIR DEPTH OUT.tsv POSFILE...
Each POSFILE holds one UCI 'position ...' line. One engine process per search, Hash 64, one thread, book off."""
import re, subprocess, sys, os, time

work, depth, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
posfiles = sys.argv[4:]
cp = open(os.path.join(work, "cp.txt")).read().strip()
classes = os.path.join(work, "trace") + ":" + os.path.join(work, "base") + ":" + cp
TIMEOUT = float(os.environ.get("SEARCH_TIMEOUT", "40"))


def search(pos, go, props=()):
    cmd = ["java", "--add-modules", "jdk.incubator.vector", *props, "-cp", classes,
           "coeusyk.game.chess.uci.UciApplication"]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    script = "\n".join(["uci", "setoption name Hash value 64", "setoption name Threads value 1",
                        "setoption name OwnBook value false", "setoption name EvalType value Classical",
                        "setoption name SyzygyOnline value false", "ucinewgame", pos, "isready", go]) + "\n"
    p.stdin.write(script)
    p.stdin.flush()
    lines, err = [], []
    import threading
    def drain():
        for l in p.stderr:
            err.append(l)
    t = threading.Thread(target=drain, daemon=True)
    t.start()
    start = time.time()
    done = False
    for l in p.stdout:
        lines.append(l.rstrip("\n"))
        if l.startswith("bestmove"):
            done = True
            break
        if time.time() - start > TIMEOUT:
            break
    if not done:
        p.stdin.write("stop\n")
        p.stdin.flush()
    try:
        p.stdin.write("quit\n")
        p.stdin.flush()
    except Exception:
        pass
    try:
        p.wait(timeout=5)
    except Exception:
        p.kill()
    t.join(timeout=2)
    return lines, err, done


def final(lines, d):
    """score (cp, mate mapped to +-30000), nodes, pv of the line at exactly depth d, and best move."""
    sc = None
    nodes = None
    pv = ""
    for l in lines:
        m = re.match(r"info depth (\d+) .*?score (cp|mate) (-?\d+).*? nodes (\d+).*? pv (.*)", l)
        if m and int(m.group(1)) == d:
            v = int(m.group(3))
            sc = v if m.group(2) == "cp" else (30000 - abs(v)) * (1 if v > 0 else -1)
            nodes = int(m.group(4))
            pv = m.group(5)
    best = None
    for l in lines:
        if l.startswith("bestmove"):
            best = l.split()[1]
    return sc, nodes, pv, best


items = []
for pf in posfiles:
    if pf.endswith(".lst"):
        for l in open(pf).read().splitlines():
            if l.strip():
                n, p = l.split("|", 1)
                items.append((n, p))
    else:
        items.append((os.path.basename(pf).replace(".txt", ""), open(pf).read().strip().splitlines()[0]))
rows = []
for name, pos in items:
    lines, err, done = search(pos, f"go depth {depth}")
    s, n, pv, m = final(lines, depth)
    if not done or s is None or m in (None, "(none)", "0000"):
        rows.append([name, "incomplete"])
        print(name, "incomplete", flush=True)
        continue
    lines_r, _, done_r = search(pos, f"go depth {depth} searchmoves {m}")
    s_res, n_res, pv_res, _ = final(lines_r, depth)
    row = dict(pos=name, m=m, s=s, n=n, s_res=s_res, n_res=n_res, pv=" ".join(pv.split()[:4]), pv_res=" ".join((pv_res or "").split()[:4]))
    # counterfactual: exempt all LMR at ply 1 under m, every iteration
    lines_c, err_c, done_c = search(pos, f"go depth {depth}",
        [f"-Dtrc.line={m}", f"-Dtrc.cfSet={m}>*", "-Dtrc.cfRed=0", "-Dtrc.root=1"])
    s_c, n_c, pv_c, m_c = final(lines_c, depth)
    cf_cands = 0
    cf_flips = 0
    last = None
    cf_m_root = None
    for l in err_c:
        mr = re.match(r"TRC i(\d+) ROOT-RESULT (\S+) score=(-?\d+)", l)
        if mr and int(mr.group(1)) == depth and mr.group(2) == m:
            cf_m_root = int(mr.group(3))
        mm = re.match(r"TRC i(\d+) +COUNTERFACTUAL: LMR exemption for (\S+)", l)
        if mm and int(mm.group(1)) == depth:
            last = mm.group(2)
            cf_cands += 1
        mm = re.match(r"TRC i(\d+) +RESULT (\S+) score=(-?\d+) lmr=false .* alphaBefore=(-?\d+)", l)
        if mm and int(mm.group(1)) == depth and last == mm.group(2):
            if int(mm.group(3)) > int(mm.group(4)):
                cf_flips += 1
            last = None
    row.update(cf_m_root=cf_m_root, m_c=m_c, s_c=s_c, n_c=n_c, cf_cands=cf_cands, cf_flips=cf_flips, done_c=done_c)
    # shadow audit at ply 1 under m
    lines_s, err_s, done_s = search(pos, f"go depth {depth}", [f"-Dtrc.line={m}", f"-Dtrc.shadow={m}"])
    s_s, n_s, pv_s, m_s = final(lines_s, depth)
    sh_n = sh_hid = shall_n = shall_hid = 0
    for l in err_s:
        mm = re.match(r"TRC i(\d+) +SHADOW \S+ .* reducedBeatsAlpha=(\w+) unreducedBeatsAlpha=(\w+)", l)
        if mm:
            hid = (mm.group(2) == "false" and mm.group(3) == "true")
            nfl = (mm.group(2) == "false")
            if nfl:
                shall_n += 1
                shall_hid += hid
                if int(mm.group(1)) == depth:
                    sh_n += 1
                    sh_hid += hid
    row.update(m_s=m_s, s_s=s_s, sh_fl_final=sh_n, sh_hidden_final=sh_hid, sh_fl_all=shall_n, sh_hidden_all=shall_hid, done_s=done_s)
    rows.append(row)
    print(row, flush=True)

import json
with open(out, "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
