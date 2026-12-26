"""G1 of plan.md: every distinct (position, move) pair of the test cuts, each move alone with Stockfish.

python3 -I grade_sf.py STOCKFISH POSITIONS_FOLDER [LIMIT]   reads features.tsv, appends to sf.tsv (resumes), 4 engines
of one thread each. POSITIONS_FOLDER holds classical.pos.tsv and nnue.pos.tsv (id TAB fen)."""
import csv
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock, local

NODES, HASH_MB, WORKERS = 1_500_000, 64, 4


def main():
    stockfish, folder = sys.argv[1], sys.argv[2]
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 10 ** 9
    fens = {}
    for ev in ("classical", "nnue"):
        fens.update(line.rstrip("\n").split("\t") for line in open(f"{folder}/{ev}.pos.tsv"))
    pairs = sorted({(r["id"], r[k]) for r in csv.DictReader(open("features.tsv"), delimiter="\t") for k in ("m", "today")})
    out = Path("sf.tsv")
    done = {tuple(line.split("\t")[:2]) for line in out.read_text().splitlines()} if out.exists() else set()
    todo = [p for p in pairs if p not in done][:limit]
    lock, mine, engines = Lock(), local(), []

    def engine():
        if not hasattr(mine, "p"):
            mine.p = subprocess.Popen([stockfish], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
            engines.append(mine.p)
            ask(mine.p, ["uci"], "uciok")
            ask(mine.p, ["setoption name Threads value 1", f"setoption name Hash value {HASH_MB}",
                         "setoption name UCI_ShowWDL value true", "isready"], "readyok")
        return mine.p

    def ask(p, commands, token):
        for command in commands:
            p.stdin.write(command + "\n")
        lines = []
        while True:
            line = p.stdout.readline()
            if not line:
                raise RuntimeError("engine ended")
            lines.append(line.strip())
            if line.startswith(token):
                return lines

    def one(pair):
        pid, move = pair
        p = engine()
        ask(p, ["ucinewgame", "isready"], "readyok")
        lines = ask(p, [f"position fen {fens[pid]}", f"go nodes {NODES} searchmoves {move}"], "bestmove")
        best = lines[-1].split()[1]
        if best != move:
            raise RuntimeError(f"{pid}: asked for {move}, got {best}")
        f = [x for x in lines if x.startswith("info depth") and " score " in x and "bound" not in x][-1].split()
        kind, value = f[f.index("score") + 1], f[f.index("score") + 2]
        w, d, l = (int(f[f.index("wdl") + i]) for i in (1, 2, 3))
        with lock, open(out, "a") as handle:
            handle.write("\t".join(map(str, (pid, move, kind, value, w, d, l, f[f.index("depth") + 1]))) + "\n")

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(one, todo))
    for p in engines:
        p.stdin.write("quit\n")
        p.stdin.flush()
    print(f"graded {len(todo)}; {len(done) + len(todo)} of {len(pairs)} pairs")


if __name__ == "__main__":
    main()
