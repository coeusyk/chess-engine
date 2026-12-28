"""One shard of the measurement: python3 probe.py match.pgn SHARD SHARDS OUT.jsonl
Every process computes the same sample; a shard takes every SHARDS-th position of it."""
import json
import multiprocessing as mp
import random
import re
import subprocess
import sys
import time

import chess

import games as G

NET = "networks/empyrean-1/empyrean-1.nnue"
PER_STRATUM, PER_GAME, SEED = 500, 2, 20261227
NODES, DEEP_NODES, DEEP_EVERY, REF_NODES = 1_000_000, 4_000_000, 10, 700_000


def sample(all_games):
    """PER_STRATUM positions a stratum, half from each half of the opening pairs, at most PER_GAME a game."""
    rng = random.Random(SEED)
    used, out = {}, []
    for s in (5, 4, 3, 2, 1, 0):  # the long games are scarce, so they are served first
        for half in (0, 1):
            pool = [g for g in all_games if g["pair"] % 2 == half and any(G.stratum(m["k"]) == s for m in g["moves"])]
            rng.shuffle(pool)
            pool.sort(key=lambda g: used.get(g["index"], 0))
            take = [g for g in pool if used.get(g["index"], 0) < PER_GAME][: PER_STRATUM // 2]
            for g in take:
                plies = [i for i, m in enumerate(g["moves"]) if G.stratum(m["k"]) == s]
                out.append(dict(game=g, ply=rng.choice(plies), s=s, half=half))
                used[g["index"]] = used.get(g["index"], 0) + 1
    rng.shuffle(out)
    for i, p in enumerate(out):
        p["i"] = i
    return out


class Uci:
    def __init__(self, cmd, options):
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send("uci")
        self.until("uciok")
        for k, v in options:
            self.send(f"setoption name {k} value {v}")
        self.send("isready")
        self.boot = self.until("readyok")

    def send(self, s):
        self.p.stdin.write(s + "\n")
        self.p.stdin.flush()

    def until(self, token):
        lines = []
        for line in self.p.stdout:
            lines.append(line.rstrip())
            if line.startswith(token):
                return lines
        raise SystemExit("engine ended: " + str(lines[-5:]))

    def search(self, position, go):
        self.send("ucinewgame")
        self.send("isready")
        self.until("readyok")
        self.send(position)
        self.send(go)
        return self.until("bestmove")


engines = {}


def start():
    base = ["java", "--add-modules", "jdk.incubator.vector", "-Xmx512m", "-jar", "lab-jars/base.jar"]
    common = [("Threads", 1), ("Hash", 16), ("PawnHashSize", 1), ("OwnBook", "false"), ("SyzygyOnline", "false")]
    engines["classical"] = Uci(base, common)
    net = Uci(base, common + [("StrictNnue", "true"), ("EvalFile", NET), ("EvalType", "NNUE")])
    assert any("490f82163824" in line for line in net.boot) and not any("without the vector" in line for line in net.boot), net.boot
    engines["nnue"] = net
    engines["ref"] = Uci(["/usr/games/stockfish"], [("Threads", 1), ("Hash", 32), ("UCI_ShowWDL", "true")])


def iterations(lines):
    by_depth = {}
    for line in lines:
        if not line.startswith("info depth") or " pv " not in line or "bound" in line:
            continue
        d, n = int(re.search(r" depth (\d+)", line)[1]), int(re.search(r" nodes (\d+)", line)[1])
        by_depth[d] = [d, n, line.split(" pv ")[1].split()[0]]
    return [by_depth[d] for d in sorted(by_depth)]


def reference(position, move):
    lines = engines["ref"].search(position, f"go nodes {REF_NODES}" + (f" searchmoves {move}" if move else ""))
    scored = [x for x in lines if x.startswith("info") and " score " in x]
    exact = [x for x in scored if "bound" not in x]
    line = (exact or scored)[-1]
    kind, value = re.search(r" score (cp|mate) (-?\d+)", line).groups()
    wdl = re.search(r" wdl (\d+) (\d+) (\d+)", line)
    out = {kind: int(value), "wdl": [int(x) for x in wdl.groups()]}
    if not move:
        out["move"] = lines[-1].split()[1]
    return out


def probe(p):
    g, ply = p["game"], p["ply"]
    board = chess.Board(g["fen"])
    history = []
    for m in g["moves"][:ply]:
        history.append(board.push_san(m["san"]).uci())
    position = "position fen " + g["fen"] + (" moves " + " ".join(history) if history else "")
    m = g["moves"][ply]
    deep = p["i"] % DEEP_EVERY == 0
    row = dict(i=p["i"], game=g["index"], half=p["half"], s=p["s"], k=m["k"], ply=ply, result=m["result"], depth=m["depth"], t=m["t"],
               deep=deep, legal=board.legal_moves.count(), ev={})
    for name in ("classical", "nnue"):
        lines = engines[name].search(position, f"go nodes {DEEP_NODES if deep else NODES}")
        row["ev"][name] = dict(it=iterations(lines), bm=lines[-1].split()[1])
    chosen = {x[2] for e in row["ev"].values() for x in e["it"]} | {e["bm"] for e in row["ev"].values() if not e["it"]}
    row["best"] = reference(position, None)
    row["moves"] = {move: reference(position, move) for move in sorted(chosen)}
    return row


if __name__ == "__main__":
    pgn, shard, shards, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    picked = sample(G.load(pgn))
    mine = [p for p in picked if p["i"] % shards == shard]
    print("positions in all", len(picked), "in this shard", len(mine), "by stratum", [sum(p["s"] == s for p in picked) for s in range(6)])
    t0 = time.time()
    with mp.Pool(4, initializer=start) as pool, open(out, "w") as f:
        for n, row in enumerate(pool.imap_unordered(probe, mine, chunksize=1), 1):
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
            if n in (4, 25) or n % 100 == 0:
                last = [e["it"][-1] for e in row["ev"].values() if e["it"]]
                print(n, "done, seconds %.0f" % (time.time() - t0), "last iterations", last, "distinct moves", len(row["moves"]), flush=True)
    print("finished", len(mine), "seconds %.0f" % (time.time() - t0))
