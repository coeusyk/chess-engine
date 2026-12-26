# When is the mate in 3 of the second go mate position found? Table sizes and both evaluators, plain go depth. Run as probe.py.
import re, subprocess, threading
J, NET = "../vex-nnue-work/qualification-20261226/requal/", "networks/empyrean-1/empyrean-1.nnue"
FEN = "1N3B2/5p2/2R2p2/1p1kpp2/1P2rp2/2P1pB2/2P1P1K1/8 w - - 0 1"
for ev in ("classical", "nnue"):
    for size in (1, 4, 16, 64, 256):
        for name, jar in (("develop", "base.jar"), ("node type", "iir.jar")):
            p = subprocess.Popen(["java", "-Xmx900m", "--add-modules", "jdk.incubator.vector", "-jar", J + jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            nn = f"setoption name EvalFile value {NET}\nsetoption name EvalType value NNUE\n" if ev == "nnue" else ""
            p.stdin.write(f"setoption name Hash value {size}\n{nn}isready\nposition fen {FEN}\ngo depth 14\n"); p.stdin.flush()
            guard = threading.Timer(90, p.kill); guard.start(); hit = None
            for line in p.stdout:
                m = re.match(r"info depth (\d+) .*score mate (\d+)(.*?) nodes (\d+)", line)
                if m and "bound" not in m[3]: hit = (int(m[1]), "mate " + m[2], int(m[4])); break
                if line.startswith("bestmove"): break
            guard.cancel(); p.kill(); print(ev, "hash", size, name, hit, flush=True)
