"""Run a verified mate suite against engine jars, cold and with a warm history table.

    python3 mate_suite_run.py SUITE.json OUT.json JAR[:label] [JAR[:label] ...]

Per position and jar, in a fresh JVM (Threads=1, Hash 16, Classical):
  cold:  ucinewgame, position, go depth D
  warm:  ucinewgame, then go nodes 300000 on the same side's 4 earlier game positions (oldest first, the table persists between go commands
         in one UCI session), then position, go depth D
D is 12 and 14. A position counts as found when the final info line at depth D reports `score mate K` with 0 < K <= the Stockfish distance N.
"""
import json
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

DEPTHS = (12, 14)
WARM_NODES = 300_000
TARGET_NODES = 4_000_000


class Engine:
    def __init__(self, jar):
        self.p = subprocess.Popen(["java", "-Xmx512m", "-XX:-UsePerfData", "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.q = queue.Queue()
        threading.Thread(target=lambda: [self.q.put(l.rstrip("\n")) for l in self.p.stdout] or self.q.put(None), daemon=True).start()
        for c in ("uci", "setoption name Threads value 1", "setoption name Hash value 16", "setoption name EvalType value Classical", "isready"):
            self.send(c)
        self.until(lambda l: l == "readyok")

    def send(self, c):
        self.p.stdin.write(c + "\n")
        self.p.stdin.flush()

    def until(self, pred, timeout=120):
        out, end = [], time.monotonic() + timeout
        while True:
            l = self.q.get(timeout=max(0.1, end - time.monotonic()))
            if l is None:
                raise RuntimeError("engine exited")
            out.append(l)
            if pred(l):
                return out

    def go(self, fen, depth, nodes=None):
        self.send(f"position fen {fen}")
        self.send(f"go depth {depth}" + (f" nodes {nodes}" if nodes else ""))
        lines = self.until(lambda l: l.startswith("bestmove"), timeout=400)
        info = [l for l in lines if l.startswith("info depth ") and " score " in l]
        score = None
        if info:
            toks = info[-1].split()
            i = toks.index("score")
            score = (toks[i + 1], int(toks[i + 2]))
        reached = int(info[-1].split()[2]) if info else 0
        return score, lines[-1].split()[1], reached

    def close(self):
        try:
            self.send("quit")
            self.p.wait(timeout=3)
        except Exception:
            self.p.kill()


def main():
    suite = json.loads(Path(sys.argv[1]).read_text())["positions"]
    jars = []
    for arg in sys.argv[3:]:
        path, _, label = arg.partition(":")
        jars.append((label or Path(path).stem, path))
    results = {label: {"cold": [], "warm": []} for label, _ in jars}
    for pos in suite:
        for label, jar in jars:
            for mode in ("cold", "warm"):
                e = Engine(jar)
                try:
                    e.send("ucinewgame")
                    e.send("isready")
                    e.until(lambda l: l == "readyok")
                    if mode == "warm":
                        for w in pos["warm_fens"]:
                            e.go(w, 64, WARM_NODES)
                    rec = {"fen": pos["fen"], "mate_in": pos["mate_in"]}
                    for d in DEPTHS:
                        # a second go from the same position continues the same warm table, so each depth gets its own fresh session
                        if d != DEPTHS[0]:
                            e.close()
                            e = Engine(jar)
                            e.send("ucinewgame")
                            e.send("isready")
                            e.until(lambda l: l == "readyok")
                            if mode == "warm":
                                for w in pos["warm_fens"]:
                                    e.go(w, 64, WARM_NODES)
                        score, move, reached = e.go(pos["fen"], d, TARGET_NODES)
                        found = bool(score and score[0] == "mate" and 0 < score[1] <= pos["mate_in"])
                        rec[f"d{d}"] = {"score": list(score) if score else None, "move": move, "found": found, "depth_reached": reached}
                    results[label][mode].append(rec)
                finally:
                    e.close()
    summary = {}
    for label in results:
        summary[label] = {}
        for mode in ("cold", "warm"):
            for d in DEPTHS:
                by = {}
                for r in results[label][mode]:
                    t = by.setdefault(str(r["mate_in"]), [0, 0])
                    t[1] += 1
                    t[0] += r[f"d{d}"]["found"]
                summary[label][f"{mode}_d{d}"] = {"found_by_mate_in": by, "found": sum(v[0] for v in by.values()), "total": sum(v[1] for v in by.values())}
    Path(sys.argv[2]).write_text(json.dumps({"summary": summary, "results": results}, indent=1) + "\n", encoding="ascii")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
