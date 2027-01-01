"""What happens to a game whose engine does not answer. No chess engine runs, a small script stands in for it and for Stockfish.

    python -I test_faults.py SYZYGY_DIR

The games go through run(), play() and verdict() as in the measurement, with a limit of half a second a search instead of 60.
"""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("four_men", HERE / "four_men.py")
f = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f)

FAKE = '''#!{python} -I
import sys, pathlib, chess
mode, count = "{mode}", pathlib.Path("{count}")
if mode == "dead":
    raise SystemExit(1)
with count.open("a") as log:
    log.write("x")
first = len(count.read_text()) == 1
board = chess.Board()
for line in sys.stdin:
    word = line.split()
    if word[0] == "uci":
        for name in {options}:
            print("option name", name, "type string")
        print("uciok", flush=True)
    elif word[0] == "isready":
        print("readyok", flush=True)
    elif word[0] == "position":
        board = chess.Board(" ".join(word[2:8]))
        for move in word[9:]:
            board.push_uci(move)
    elif word[0] == "go" and not (mode == "silent" or mode == "silent once" and first):
        print("info depth 1 score cp 0 nodes 1 pv a1a1")
        print("bestmove", "a1a1" if mode == "illegal" else next(iter(board.legal_moves)).uci(), flush=True)
    elif word[0] == "quit":
        break
'''


def case(tables, goal, engine, opponent="legal"):
    """(verdict, results by arm and attempt) of one position, played by all three arms through the real run()."""
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        row = next(r for r in f.positions(HERE / "positions.tsv") if r["goal"] == goal)
        table, out = folder / "one.tsv", folder / "games.jsonl"
        table.write_text("\t".join(row) + "\n" + "\t".join(row.values()) + "\n", encoding="utf-8")
        options = [*f.tool.VEX_OPTIONS, "EvalFile", "StrictNnue"]
        for name, mode in (("engine", engine), ("opponent", opponent)):
            (folder / name).write_text(FAKE.format(python=sys.executable, mode=mode, count=folder / (name + ".count"), options=options), encoding="utf-8")
            (folder / name).chmod(0o700)
        real = f.arms("", "", "")[1]
        f.arms = lambda *_: ([str(folder / "engine")], real)
        f.verify = lambda **_: None
        f.WORKERS, f.tool.SEARCH_SECONDS = 1, 0.5
        with contextlib.redirect_stdout(io.StringIO()) as text:
            f.run(tables, table, "", "", "", str(folder / "opponent"), out)
        games = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
        with contextlib.redirect_stdout(io.StringIO()) as text:
            f.verdict(table, out)
        return json.loads(text.getvalue()), [(g["arm"], g["attempt"], g["result"], g["ending"]) for g in games]


def main(tables):
    arms = f.arms
    checks = [
        ("engine silent twice", ("win", "silent"), 6, "no bestmove", False),
        ("engine silent twice in a drawn position", ("draw", "silent"), 6, "no bestmove", False),
        ("opponent silent twice", ("draw", "legal", "silent"), None, None, None),
        ("engine does not start twice", ("win", "dead"), 6, "", False),
        ("engine silent once, then plays", ("win", "silent once"), 4, None, True),
        ("illegal move twice", ("win", "illegal"), 6, "illegal move by Vex", True)]
    for name, arguments, games, ending, complete in checks:
        f.arms = arms
        answer, played = case(tables, *arguments)
        if name == "opponent silent twice":  # a game that the engine spoils with its first move never reaches the opponent
            complete = not any("no bestmove" in g[3] for g in played)
        else:
            assert len(played) == games, (name, played)
        if ending is not None:
            assert all(g[2] == "unresolved" and ending in g[3] for g in played), (name, played)
        assert answer["complete"] == complete, (name, answer)
        assert (answer["verdict"] == "none, the run is incomplete") == (not complete), (name, answer["verdict"])
        print(f"ok  {name}: {len(played)} games, complete {answer['complete']}, verdict {answer['verdict']!r}, last ending {played[-1][3]!r}")
    print("fault handling ok")


if __name__ == "__main__":
    main(sys.argv[1])
