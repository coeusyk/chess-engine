"""cross_engine.py run OUT.jsonl | judge OUT.jsonl JUDGED.jsonl | smoke OUT.jsonl      Vex, chess22k and Stockfish on the 31 bench positions

Run in the folder with the jars, with EXTERNAL_ENGINES naming the folder of the pinned engines and `pr` beside it (the checkout with the tools).
It reuses the UCI client of x1_probe.py and the pins of tools/external-engines.json. It plays no games.

Settings: one thread, 64 MB, no book, no tablebases, one process per engine and round, one untimed pass at depth 10 to warm the Java engines up,
`ucinewgame` before every search, the order of the engines rotated every round.
  depth    go depth 15, one search per position. The time to every shallower depth is read from the info lines
  time     go movetime 1000
What the numbers mean:
  depth    is each engine's own iteration number. Reductions, extensions and pruning differ, so equal depth is not equal work or equal strength
  nodes    Vex counts main search nodes that survive the early exits, without quiescence. chess22k and Stockfish count moves made, quiescence included.
           Moves made by Vex come from `--bench-node-accounting`, as a ratio over the same 31 positions
  judge    Stockfish 19 at depth 22 scores the move each engine chose after one second against its own best move. The judge is related to one contestant,
           so its verdict on Stockfish is not evidence. 31 positions rank nothing
"""
import importlib.util, json, os, pathlib, sys, time

HERE = pathlib.Path(__file__).resolve().parent
PR = HERE.parent / "pr"
spec = importlib.util.spec_from_file_location("x1", PR / "docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment-data/x1_probe.py")
x1 = importlib.util.module_from_spec(spec); spec.loader.exec_module(x1)
BENCH = json.loads((HERE / "diag-positions.json").read_text())["bench"]
ROOT = pathlib.Path(os.environ["EXTERNAL_ENGINES"])
PINS = {e["id"]: e for e in json.loads((PR / "tools/external-engines.json").read_text(encoding="utf-8"))["engines"]}
JAVA = ["java", "--add-modules", "jdk.incubator.vector", "-jar"]
NNUE = {"EvalType": "NNUE", "EvalFile": "empyrean-1.nnue"}
CLASSICAL = {"EvalType": "Classical"}


def external(name):
    e = PINS[name]
    if x1.sha256(ROOT / e["artifact"]) != e["sha256"]:
        raise SystemExit(f"{name} is not the pinned file")
    put = lambda s: s.replace("{root}", str(ROOT)).replace("{java}", "java")
    return [put(e["launch"]["cmd"]), *map(put, e["launch"]["args"])], put(e["launch"]["dir"]), {}


ENGINES = {
    "vex-classical": lambda: (JAVA + ["develop-722c336a.jar"], None, CLASSICAL),
    "vex-empyrean": lambda: (JAVA + ["develop-722c336a.jar"], None, NNUE),
    "584-classical": lambda: (JAVA + ["mate-verify.jar"], None, CLASSICAL),
    "584-empyrean": lambda: (JAVA + ["mate-verify.jar"], None, NNUE),
    "chess22k": lambda: external("chess22k-1.14"),
    "stockfish-19": lambda: external("stockfish-19"),
}


def start(name):
    argv, cwd, options = ENGINES[name]()
    e = x1.Uci(argv, cwd)
    e.handshake({"Hash": 64, "Threads": 1, "OwnBook": "false", "SyzygyOnline": "false", **options})
    return e


def field(tokens, name):
    return int(tokens[tokens.index(name) + 1]) if name in tokens else None


def score(tokens):
    i = tokens.index("score"); return tokens[i + 1], int(tokens[i + 2])


def search(e, fen, go, limit=300):
    e.send("ucinewgame"); e.send("isready"); e.read_until(lambda s: s == "readyok", 60); e.send("position fen " + fen)
    t = time.perf_counter(); e.send(go); lines, end = e.read_until(lambda s: s.startswith("bestmove"), limit); wall = (time.perf_counter() - t) * 1000
    if end is None:
        raise SystemExit(f"no bestmove for {fen}")
    info = [s.split() for s in lines if s.startswith("info") and " score " in s and " depth " in s and "bound" not in s]
    last = info[-1] if info else []
    return {"wall_ms": round(wall, 2), "best": end.split()[1], "depth": field(last, "depth"), "seldepth": field(last, "seldepth"), "nodes": field(last, "nodes"),
            "score": score(last) if last else None, "to_depth": {field(s, "depth"): [field(s, "time"), field(s, "nodes")] for s in info}}


def run(path, rounds, positions, depth, movetime):
    names = list(ENGINES)
    with open(path, "x") as out:
        for r in range(rounds):
            for name in names[r % len(names):] + names[:r % len(names)]:
                e = start(name)
                for fen in positions:
                    search(e, fen, "go depth 10")
                for part, go in (("depth", f"go depth {depth}"), ("time", f"go movetime {movetime}")):
                    for i, fen in enumerate(positions, 1):
                        out.write(json.dumps({"round": r, "engine": name, "part": part, "pos": i, **search(e, fen, go)}) + "\n"); out.flush()
                e.close()


def judge(path, target):
    rows = [json.loads(s) for s in open(path)]
    e = start("stockfish-19")
    with open(target, "x") as out:
        for i, fen in enumerate(BENCH, 1):
            free = search(e, fen, "go depth 22")
            moves = {r["best"] for r in rows if r["part"] == "time" and r["pos"] == i} | {free["best"]}
            for m in sorted(moves):
                out.write(json.dumps({"pos": i, "move": m, "leader": free["best"], "score": search(e, fen, f"go depth 22 searchmoves {m}")["score"]}) + "\n"); out.flush()
    e.close()


if __name__ == "__main__":
    what, *paths = sys.argv[1:]
    if what == "smoke":
        run(paths[0], 1, BENCH[1:3], 8, 100)
    elif what == "run":
        run(paths[0], 3, BENCH, 15, 1000)
    else:
        judge(*paths)
