"""Real clock check of the answer after a fail high, for an exclusive session on an idle host (PR #591).

python clock_real.py DEVELOP_JAR CANDIDATE_JAR NETWORK POSITIONS_TSV STOCKFISH COUNT OUT.jsonl

POSITIONS_TSV is positions.tsv of the time by effort study (columns remaining_ms and fen). Each position is searched by
both jars, one at a time, in alternating order, on the clock its game had (5+0.05). Times come from time.monotonic():
the wall clock of the development computer steps back. Every output line and TIMEDIAG line is written to OUT.jsonl, so
the counts can be redone. Legality comes from Stockfish's perft, which shares no code with Vex.

The run passes only if all hold (fixed before the run):
  1. no illegal best move and no illegal ponder move from either jar;
  2. in every search the last line of the first variation starts with the best move;
  3. develop prints no bound; a candidate bound is on the last such line, is not a mate score, and its move is not the
     move of the last unmarked line before it;
  4. no search answers later than the clock it had (a forfeit), and the candidate has at most 2 more searches than
     develop with an engine elapsed time over 15 ms past the hard limit (a garbage collection pause hits either jar);
  5. the candidate's 99th percentile of (elapsed - hard) over the searches cut by the hard limit is at most develop's
     plus 5 ms;
  6. the candidate prints a bound in at least 0.3 and at most 2.5 percent of the searches (the study: 0.73 percent at the
     position's own clock, the first smoke run 1.0). Outside that the run did not exercise the rule as described and the
     reason has to be found before it counts.
It does not show that the changed moves are better ones, and it says nothing about strength or adjudication."""
import csv
import json
import random
import subprocess
import sys
import tempfile
import time

SEED = 20261228
INC_MS = 50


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


class Engine:
    def __init__(self, jar, network):
        self.errors = tempfile.NamedTemporaryFile("w+", delete=False, suffix=".err")
        self.p = subprocess.Popen(["java", "-Xmx512m", "--add-modules", "jdk.incubator.vector",
                                   "-Dvex.time.diagnostics=true", "-jar", jar], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=self.errors, text=True, bufsize=1)
        self.reader = open(self.errors.name)
        self.ask("uci", "uciok")
        for option in ("Hash value 16", f"EvalFile value {network}", "EvalType value NNUE", "StrictNnue value true"):
            self.say("setoption name " + option)
        self.ask("isready", "readyok")
        for _ in range(3):  # warm the JVM before anything counts
            self.say("position startpos")
            self.ask("go movetime 3000", "bestmove")
        self.reader.read()

    def say(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def ask(self, line, token):
        self.say(line)
        out = []
        while True:
            answer = self.p.stdout.readline()
            if not answer:
                sys.exit("engine ended")
            out.append(answer.strip())
            if answer.startswith(token):
                return out

    def search(self, fen, clock):
        self.say("ucinewgame")
        self.ask("isready", "readyok")
        self.say("position fen " + fen)
        start = time.monotonic()
        out = self.ask(f"go wtime {clock} btime {clock} winc {INC_MS} binc {INC_MS}", "bestmove")
        wall = (time.monotonic() - start) * 1000
        timing = {}
        for line in self.reader.read().splitlines():  # written before bestmove, so it is complete here
            if line.startswith("TIMEDIAG "):
                timing = dict(word.split("=", 1) for word in line.split()[1:] if "=" in word)
        return {"out": out, "wall_ms": round(wall, 1), "timing": timing}


def first_lines(out):
    return [x for x in out if x.startswith("info ") and " pv " in x]


def faults_of(oracle, fen, name, run, clock):
    out, faults = run["out"], []
    words = out[-1].split()
    best, legal = words[1], legal_moves(oracle, fen)
    if legal and best not in legal:
        faults.append(f"{name}: illegal best move")
    elif "ponder" in words and words[3] not in legal_moves(oracle, fen, [best]):
        faults.append(f"{name}: illegal ponder move")
    lines = first_lines(out)
    if lines and lines[-1].split(" pv ")[1].split()[0] != best:
        faults.append(f"{name}: last line is not the answer")
    marked = [x for x in out if "lowerbound" in x]
    if marked:
        if name == "develop":
            faults.append("develop: printed a bound")
        earlier = [x for x in lines if "lowerbound" not in x]
        if marked != lines[-1:] or " score mate " in marked[0]:
            faults.append(f"{name}: bound line out of place")
        elif earlier and earlier[-1].split(" pv ")[1].split()[0] == best:
            faults.append(f"{name}: bound for the move of the line before")
    if run["wall_ms"] > clock:
        faults.append(f"{name}: forfeit")
    return faults, bool(marked)


def percentile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))] if values else None


def main():
    develop_jar, cand_jar, network, table, stockfish, count, out_path = sys.argv[1:8]
    rows = list(csv.DictReader(open(table), delimiter="\t"))
    random.Random(SEED).shuffle(rows)
    rows = rows[:int(count)]
    oracle = subprocess.Popen([stockfish], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    engines = {"develop": Engine(develop_jar, network), "cand": Engine(cand_jar, network)}
    faults, bounds, over, walls, moves_differ = [], 0, {"develop": [], "cand": []}, {"develop": [], "cand": []}, 0
    with open(out_path, "w") as out:
        for i, row in enumerate(rows):
            fen, clock = row["fen"], max(100, int(row["remaining_ms"]))
            if not legal_moves(oracle, fen):
                continue
            record = {"id": row["id"], "fen": fen, "clock_ms": clock, "faults": []}
            for name in ("develop", "cand") if i % 2 == 0 else ("cand", "develop"):
                run = engines[name].search(fen, clock)
                found, marked = faults_of(oracle, fen, name, run, clock)
                record[name], record["faults"] = run, record["faults"] + found
                bounds += marked and name == "cand"
                walls[name].append(run["wall_ms"])
                t = run["timing"]
                if t and t.get("aborted_depth", "-1") not in ("-1", "0"):
                    over[name].append(int(t["elapsed_ms"]) - int(t["hard_ms"]))
            moves_differ += record["develop"]["out"][-1].split()[1] != record["cand"]["out"][-1].split()[1]
            faults += record["faults"]
            out.write(json.dumps(record) + "\n")
    for engine in engines.values():
        engine.say("quit")
    searched = len(walls["cand"])
    tail = {name: percentile(values, 0.99) for name, values in over.items()}
    share = 100 * bounds / searched
    late = {name: sum(x > 15 for x in values) for name, values in over.items()}
    print(f"more than 15 ms past the hard limit: develop {late['develop']}, candidate {late['cand']}")
    tail_ok = (None not in tail.values() and tail["cand"] <= tail["develop"] + 5
               and late["cand"] <= late["develop"] + 2)
    print(f"{searched} positions, each jar once; faults {len(faults)}; candidate bounds {bounds} ({share:.2f} percent); "
          f"best moves that differ between the jars {moves_differ} (both searches are timed, so not only the rule)")
    for name in ("develop", "cand"):
        print(f"  {name}: cut by the hard limit {len(over[name])}, elapsed - hard p99 {tail[name]} ms, "
              f"max {max(over[name], default=None)} ms; wall p99 {percentile(walls[name], 0.99)} ms, "
              f"max {max(walls[name])} ms")
    for fault in sorted(set(faults)):
        print(f"  FAULT {faults.count(fault)} x {fault}")
    passed = not faults and tail_ok and 0.3 <= share <= 2.5
    print("PASS" if passed else "FAIL")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
