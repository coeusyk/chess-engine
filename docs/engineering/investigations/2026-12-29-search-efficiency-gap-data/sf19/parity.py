"""python -I parity.py UNPATCHED_BINARY JOBS HARNESS_ROWS DEPTH HASH : the unpatched engine over UCI, a new game per position."""
import json
import subprocess
import sys

binary, jobs, rows, depth, hash_mb = sys.argv[1:6]
last = {}
for line in open(rows):
    r = json.loads(line)
    if r["depth"] == int(depth):
        last[r["id"]] = r
p = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
p.stdin.write(f"setoption name Hash value {hash_mb}\n")
same = total = 0
for line in open(jobs):
    i, fen = line.rstrip("\n").split("\t")
    p.stdin.write(f"ucinewgame\nposition fen {fen}\ngo depth {depth}\n")
    nodes = None
    while True:
        out = p.stdout.readline()
        if out.startswith("info") and " nodes " in out:
            nodes = int(out.split(" nodes ")[1].split()[0])
        if out.startswith("bestmove"):
            move = out.split()[1]
            break
    ok = i in last and last[i]["moves"] == nodes and last[i]["move"] == move
    same += ok
    total += 1
    if not ok:
        print("differs", i, nodes, move, last.get(i, {}).get("moves"), last.get(i, {}).get("move"))
p.stdin.write("quit\n")
print(f"{same} of {total} positions equal in nodes and move at depth {depth}, hash {hash_mb}")
