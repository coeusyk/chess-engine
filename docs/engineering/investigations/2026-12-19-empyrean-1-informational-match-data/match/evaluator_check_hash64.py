"""Which evaluator really played? Usage: evaluator_check.py RUN_DIR [PGN] [LIMIT]. Searches only, no games.

Each engine makes the first move of one game per pair from an empty table. That search is repeated at its recorded depth with Classical
and with the network, and the printed score is compared with the one in the PGN. The side's own evaluator must match far more often.

DIAGNOSTIC COPY, not the frozen check. Identical to bin/evaluator_check.py of the run folder except one line: the replay sets Hash 64,
the match's registered table size, where the frozen script sets 16 (the earlier match's size). Run after the frozen check failed, to
test whether that mismatch alone explains the failure. It does not replace the frozen result.
"""
import collections
import json
import pathlib
import re
import subprocess
import sys

run = pathlib.Path(sys.argv[1])
cfg = json.loads((run / "run.json").read_text())
pgn = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else run / "out/match.pgn").read_text(encoding="utf-8", errors="replace")
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 400
rows = []
for b in [b for b in re.split(r"(?m)^(?=\[Event\s)", pgn) if b.strip()][:limit]:
    tag = dict(re.findall(r'(?m)^\[(\w+) "([^"]*)"\]', b))
    m = re.search(r"\{([+-]?\d+\.\d+)/(\d+) ", b.split("\n\n", 1)[1])
    if m:
        rows.append((tag["White"] if tag["FEN"].split()[1] == "w" else tag["Black"], tag["FEN"], round(float(m[1]) * 100), int(m[2])))
scores = {}
for ev in ("classical", "nnue"):
    p = subprocess.Popen(["java", "--add-modules", "jdk.incubator.vector", "-Xmx512m", "-jar", str(run / cfg["jar"])], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    say = lambda s: p.stdin.write(s + "\n")
    say("setoption name Hash value 64")
    if ev == "nnue":
        say("setoption name EvalFile value " + str((run / cfg["net"]).resolve()))
        say("setoption name StrictNnue value true")
        say("setoption name EvalType value NNUE")
    for i, (_, fen, _, d) in enumerate(rows):
        say("ucinewgame"); say("position fen " + fen); say(f"go depth {d}")
        s = None
        for line in p.stdout:
            x = re.match(rf"info depth {d} .*?score cp (-?\d+)", line)
            s = int(x[1]) if x else s
            if line.startswith("bestmove"):
                break
        scores[ev, i] = s
    say("quit"); p.wait(20)
hit = collections.Counter(); n = collections.Counter(r[0] for r in rows)
for i, (side, _, cp, _) in enumerate(rows):
    for ev in ("classical", "nnue"):
        hit[side, ev] += scores[ev, i] == cp
print(json.dumps({side: {"searches": n[side], "same score with classical": hit[side, "classical"], "same score with network": hit[side, "nnue"]} for side in sorted(n)}, indent=1))
own = {"NEW": "nnue", "OLD": "classical"}
ok = all(n[s] and hit[s, e] >= 0.9 * n[s] and hit[s, "classical" if e == "nnue" else "nnue"] <= 0.2 * n[s] for s, e in own.items())
print("evaluator check:", "PASS" if ok else "FAIL", "(own evaluator at least 90 percent, the other at most 20 percent)")
