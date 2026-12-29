"""UCI behaviour at short and long budgets (PR #591): exactly one bestmove, legal, no answer later than the budget.

python3 -I behaviour_check.py JAR NETWORK CUTS_IN STOCKFISH POSITIONS OUT.jsonl

Criteria, fixed before the run: for every go there is exactly one bestmove line (none more up to the readyok that follows
it, with a 200 ms settle); the move and ponder move are legal (Stockfish perft, no code shared with Vex); the last line of
the first variation, when there is one, starts with the answer; a lowerbound appears only on that last line and is not a
mate score; a clock search answers within the clock it had and a movetime search within movetime plus 250 ms (a margin for
a shared host, this is not a timing result); a go infinite or go ponder search answers only after stop. It says nothing
about strength. CUTS_IN has evaluator TAB id TAB budget TAB fen."""
import json
import queue
import random
import subprocess
import sys
import threading
import time

GOES = [("clock", 20), ("clock", 100), ("clock", 1000), ("clock", 6000), ("movetime", 1), ("movetime", 30),
        ("movetime", 700), ("nodes", 1), ("nodes", 2000), ("nodes", 150000), ("infinite", 5), ("infinite", 400),
        ("ponder", 300)]


def reader(pipe, into):
    for line in pipe:
        into.put((time.monotonic(), line.strip()))


class Engine:
    def __init__(self, jar, network):
        self.p = subprocess.Popen(["java", "-Xmx384m", "--add-modules", "jdk.incubator.vector", "-jar", jar],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                  bufsize=1)
        self.lines = queue.Queue()
        threading.Thread(target=reader, args=(self.p.stdout, self.lines), daemon=True).start()
        self.say("uci")
        self.until("uciok")
        for option in ("Hash value 16", f"EvalFile value {network}", "EvalType value NNUE", "StrictNnue value true"):
            self.say("setoption name " + option)
        self.say("isready")
        self.until("readyok")
        for _ in range(2):
            self.say("position startpos")
            self.say("go movetime 2000")
            self.until("bestmove")

    def say(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def until(self, token, timeout=60):
        out = []
        while True:
            at, line = self.lines.get(timeout=timeout)
            out.append((at, line))
            if line.startswith(token):
                return out


def legal_moves(oracle, fen, moves=()):
    oracle.stdin.write("position fen " + fen + (" moves " + " ".join(moves) if moves else "") + "\ngo perft 1\n")
    oracle.stdin.flush()
    out = set()
    while True:
        line = oracle.stdout.readline()
        if not line:
            sys.exit("stockfish ended")
        if line.startswith("Nodes searched"):
            return out
        head = line.split(":")[0]
        if ":" in line and len(head) in (4, 5):
            out.add(head)


def one(engine, oracle, fen, kind, amount):
    faults = []
    engine.say("ucinewgame")
    engine.say("position fen " + fen)
    engine.say("isready")
    engine.until("readyok")
    go = {"clock": f"go wtime {amount} btime {amount}", "movetime": f"go movetime {amount}",
          "nodes": f"go nodes {amount}", "infinite": "go infinite",
          "ponder": "go ponder wtime 900 btime 900"}[kind]
    start = time.monotonic()
    engine.say(go)
    early = []
    if kind in ("infinite", "ponder"):
        time.sleep(amount / 1000)
        while not engine.lines.empty():
            early.append(engine.lines.get())
        if any(line.startswith("bestmove") for _, line in early):
            faults.append("bestmove before stop")
        engine.say("ponderhit" if kind == "ponder" else "stop")
    out = early + engine.until("bestmove")
    answered = out[-1][0]
    time.sleep(0.2)
    engine.say("isready")
    after = engine.until("readyok")
    text = [line for _, line in out + after]
    bests = [line for line in text if line.startswith("bestmove")]
    if len(bests) != 1:
        faults.append(f"{len(bests)} bestmove lines")
    words = bests[0].split()
    best, legal = words[1], legal_moves(oracle, fen)
    if legal and best not in legal:
        faults.append("illegal best move")
    elif legal and "ponder" in words and words[3] not in legal_moves(oracle, fen, [best]):
        faults.append("illegal ponder move")
    lines = [x for x in text if x.startswith("info ") and " pv " in x and " multipv " not in x]
    if lines and lines[-1].split(" pv ")[1].split()[0] != best:
        faults.append("last line is not the answer")
    marked = [x for x in text if "lowerbound" in x]
    if marked and (marked != lines[-1:] or " score mate " in marked[0]):
        faults.append("bound line out of place")
    ms = (answered - start) * 1000
    if kind == "clock" and ms > max(amount, 100):
        faults.append("later than the clock")
    if kind == "movetime" and ms > amount + 250:
        faults.append("later than movetime plus margin")
    return {"go": go, "ms": round(ms, 1), "best": best, "bound": bool(marked), "faults": faults, "out": text}


def main():
    jar, network, cuts, stockfish, count, out_path = sys.argv[1:7]
    fens = sorted({line.rstrip("\n").split("\t")[3] for line in open(cuts)})
    random.Random(20261226).shuffle(fens)
    oracle = subprocess.Popen([stockfish], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    engine = Engine(jar, network)
    faults, bounds, searches, slowest = [], 0, 0, {}
    with open(out_path, "w") as out:
        for fen in fens[:int(count)]:
            for kind, amount in GOES:
                run = one(engine, oracle, fen, kind, amount)
                searches += 1
                bounds += run["bound"]
                faults += [f"{kind} {amount}: {f}" for f in run["faults"]]
                slowest[kind, amount] = max(slowest.get((kind, amount), 0), run["ms"])
                out.write(json.dumps({"fen": fen, **run}) + "\n")
    engine.say("quit")
    print(f"{searches} searches on {count} positions; bound answers {bounds}; faults {len(faults)}")
    for fault in sorted(set(faults)):
        print(f"  FAULT {faults.count(fault)} x {fault}")
    print("slowest answer by go (ms, shared host, not a timing result):",
          ", ".join(f"{k} {a}: {slowest[k, a]:.0f}" for k, a in GOES if k in ("clock", "movetime")))
    print("PASS" if not faults else "FAIL")


if __name__ == "__main__":
    main()
