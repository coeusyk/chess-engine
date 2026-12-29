"""C4u of plan.md: the ponder move of a bound answer against the reply Stockfish chooses, with unmarked answers of the
same run beside it. python3 -I ponder.py uci-nodes.jsonl   (one Stockfish thread, 300,000 nodes a reply)."""
import json
import random
import shutil
import subprocess
import sys

engine = subprocess.Popen([shutil.which("stockfish-18")], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True, bufsize=1)


def reply(fen, move):
    engine.stdin.write(f"ucinewgame\nposition fen {fen} moves {move}\ngo nodes 300000\n")
    engine.stdin.flush()
    while True:
        line = engine.stdout.readline()
        if not line:
            sys.exit("stockfish ended")
        if line.startswith("bestmove"):
            return line.split()[1]


def count(label, rows):
    n = hit = none = 0
    for r in rows:
        words = r["cand_out"][-1].split() if "cand_out" in r else None
        if words is None:
            continue
        if "ponder" not in words:
            none += 1
            continue
        n += 1
        hit += reply(r["fen"], words[1]) == words[3]
    print(f"{label}: ponder move given {n}, none {none}, equals Stockfish's reply {hit} ({hit / max(n, 1):.0%})")


def main():
    rows = [json.loads(line) for line in open(sys.argv[1])]
    count("bound answers", [r for r in rows if r["marked"]])
    # unmarked rows keep no output; search them again with the candidate jar for a comparison of 100
    others = random.Random(20261227).sample([r for r in rows if not r["marked"]], 100)
    cand = subprocess.Popen(["java", "-Xmx512m", "--add-modules", "jdk.incubator.vector", "-jar", "jars/cand.jar"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                            bufsize=1)

    def ask(line, token):
        cand.stdin.write(line + "\n")
        cand.stdin.flush()
        while True:
            answer = cand.stdout.readline()
            if not answer:
                sys.exit("engine ended")
            if answer.startswith(token):
                return answer.strip()

    for option in ("Hash value 16", "EvalFile value " + sys.argv[2], "StrictNnue value true"):
        cand.stdin.write("setoption name " + option + "\n")
    for r in others:
        cand.stdin.write("setoption name EvalType value " + ("NNUE" if r["id"].startswith("nnue") else "Classical") + "\n")
        cand.stdin.write("ucinewgame\n")
        ask("isready", "readyok")
        cand.stdin.write("position fen " + r["fen"] + "\n")
        r["cand_out"] = [ask(r["go"], "bestmove")]
    cand.stdin.write("quit\n")
    count("unmarked answers (100 sampled)", others)
    engine.stdin.write("quit\n")


if __name__ == "__main__":
    main()
