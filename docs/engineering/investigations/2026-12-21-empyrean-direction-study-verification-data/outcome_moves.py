#!/usr/bin/env python3
"""Does the engine's move keep the tablebase result? Searches only, no games.

For every position of a WDL-labelled JSONL set the engine searches a fixed node budget from an empty table, and
python-chess probes the local Syzygy tables after the move it returns. A move passes when a won position stays won and a
drawn position stays drawn. Lost positions are skipped, because every move keeps a loss. The printed score is stored too,
so that the sign of the score and the quality of the move can be compared on the same search.

usage: outcome_moves.py --jar JAR --network NET --set SET.jsonl --syzygy DIR --nodes N --out OUT.json
                        [--raw] [--classes KPK,KRPKR]
--raw passes -Dvex.diag.rawNnue=true, which only the study's diagnostic jar understands. Any other jar must be run without it.
"""
import argparse
import collections
import json
import subprocess

import chess
import chess.syzygy

NOT_DECIDED_BY_50 = {2: 1, 1: 0, 0: 0, -1: 0, -2: -1}  # a cursed win or a blessed loss counts as a draw


class Engine:
    def __init__(self, jar, network, raw, hash_mb=16):
        cmd = ["java", "--add-modules", "jdk.incubator.vector"] + (["-Dvex.diag.rawNnue=true"] if raw else [])
        self.p = subprocess.Popen(cmd + ["-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.send("uci"), self.until("uciok")
        for name, value in (("EvalType", "NNUE"), ("EvalFile", network), ("StrictNnue", "true"), ("Hash", hash_mb),
                            ("Threads", 1)):
            self.send(f"setoption name {name} value {value}")
        self.send("isready")
        self.ready = self.until("readyok")

    def send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def until(self, token):
        lines = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("the engine ended: " + " | ".join(lines[-3:]))
            lines.append(line.strip())
            if line.startswith(token):
                return lines

    def go(self, fen, limit):
        """(best move, ("cp" or "mate", value) or None, depth) of a search from an empty table."""
        self.send("ucinewgame"), self.send(f"position fen {fen}"), self.send(f"go {limit}")
        lines = self.until("bestmove")
        score, depth = None, 0
        for line in lines:
            t = line.split()
            if t and t[0] == "info" and "score" in t:
                i = t.index("score")
                score, depth = (t[i + 1], int(t[i + 2])), int(t[t.index("depth") + 1])
        return lines[-1].split()[1], score, depth

    def quit(self):
        self.send("quit")
        self.p.wait(timeout=10)


def main():
    p = argparse.ArgumentParser()
    for name in ("jar", "network", "set", "syzygy", "out"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--nodes", type=int, default=50_000)
    p.add_argument("--raw", action="store_true")
    p.add_argument("--classes", default="")
    a = p.parse_args()
    wanted = set(filter(None, a.classes.split(",")))
    rows = [json.loads(line) for line in open(a.set, encoding="utf-8") if line.strip()]
    engine, results = Engine(a.jar, a.network, a.raw), []
    with chess.syzygy.open_tablebase(a.syzygy) as tb:
        for r in rows:
            cls = r.get("cls") or r.get("class") or r.get("material")
            if wanted and cls not in wanted:
                continue
            board = chess.Board(r["fen"])
            before = NOT_DECIDED_BY_50[tb.probe_wdl(board)]
            if before < 0 or board.is_game_over():
                continue
            move, score, depth = engine.go(r["fen"], f"nodes {a.nodes}")
            board.push(chess.Move.from_uci(move))
            after = 1 if board.is_checkmate() else 0 if board.is_stalemate() or board.is_insufficient_material() \
                else -NOT_DECIDED_BY_50[tb.probe_wdl(board)]
            results.append({"id": r.get("id", r["fen"]), "cls": cls, "wdl": before, "ok": after == before,
                            "move": move, "score": score, "depth": depth})
    engine.quit()
    json.dump({"network": a.network.rsplit("/", 1)[-1], "raw": a.raw, "nodes": a.nodes, "rows": results}, open(a.out, "w"))
    table = collections.defaultdict(lambda: [0, 0])
    for r in results:
        for key in ((r["cls"], r["wdl"]), ("ALL", r["wdl"])):
            table[key][0] += r["ok"]
            table[key][1] += 1
    print(a.network.rsplit("/", 1)[-1], "raw" if a.raw else "production", a.nodes, "nodes:",
          "  ".join(f"{c} {'win' if w else 'draw'} {k}/{n}" for (c, w), (k, n) in sorted(table.items())))


if __name__ == "__main__":
    main()
