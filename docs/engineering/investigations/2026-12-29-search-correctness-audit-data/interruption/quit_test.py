import sys, time, chess, subprocess
sys.path.insert(0, "@WORK@/work/c3")
from uci_drv import *
cases = [("go ponder wtime 1000 btime 1000", [], True), ("go infinite", [("Threads", 4)], True),
         ("go depth 60", [("Threads", 4), ("EvalType", "NNUE")], True), ("go mate 1", [], True),
         ("go infinite", [], False), ("go ponder depth 2", [], False), ("go nodes 1000000000", [("Threads", 4)], False)]
for go, opts, send_quit in cases:
    for delay in (0, 0.05, 0.5):
        e = Eng(opts=opts)
        e.send("position startpos")
        e.send(go)
        time.sleep(delay)
        t = time.time()
        if send_quit: e.send("quit")
        else: e.p.stdin.close()
        try: e.p.wait(15); rc = e.p.returncode
        except subprocess.TimeoutExpired: rc = "HUNG"; e.p.kill()
        time.sleep(0.1)
        bms = [l for _, l in e.log if l.startswith("bestmove")]
        legal = [m.uci() for m in chess.Board().legal_moves]
        ok = len(bms) == 1 and bms[0].split()[1] in legal
        errs = [x for x in e.err if "Exception" in x]
        print(f"{'quit' if send_quit else 'EOF '} {go!r:38} opts={opts} delay={delay}: rc={rc} {time.time()-t:.2f}s bestmoves={bms} ok={ok} {errs[:2]}")
