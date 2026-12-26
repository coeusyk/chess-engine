# Work behind UciGoMateTest.goMateKeepsSearchingWhenOnlyALongerMateExists: from the first mate longer than N to two depths later.
# Run from the node type worktree under the shared lock: python3 probe.py  (Classical, default Hash, as the test)
import re, subprocess, threading, time
J = "../vex-nnue-work/qualification-20261226/requal/"
CASES = {"case 1": "1K3RQ1/ppn3p1/r3N1pq/2pN4/2b1kPB1/b5r1/8/2BR4 w - - 0 1", "case 2": "1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1"}
BUILDS = {"develop": ("base.jar", []), "node type": ("iir.jar", []), "node type, key off": ("iir.jar", ["-Dvex.off=iir"]), "late quiet": ("lq.jar", [])}
for case, fen in CASES.items():
    for name, (jar, flags) in BUILDS.items():
        p = subprocess.Popen(["java", "-Xmx512m", "--add-modules", "jdk.incubator.vector", *flags, "-jar", J + jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        p.stdin.write(f"position fen {fen}\ngo mate 2\n"); p.stdin.flush()
        guard = threading.Timer(240, p.kill); guard.start(); found, rows, t0 = None, [], time.monotonic()
        for line in p.stdout:
            m = re.match(r"info depth (\d+) .*score (cp|mate) (-?\d+)(.*?) nodes (\d+)", line)
            if not m or "bound" in m[4]: continue
            if found is None and m[2] == "mate" and int(m[3]) > 2: found = int(m[1]); t_found = time.monotonic()
            if found: rows.append((int(m[1]), m[2] + m[3], int(m[5]), round(time.monotonic() - t0, 1)))
            if found and int(m[1]) >= found + 2: break
        guard.cancel(); p.kill()
        print(case, "|", name, "| first longer mate at depth", found, "|", rows, flush=True)
