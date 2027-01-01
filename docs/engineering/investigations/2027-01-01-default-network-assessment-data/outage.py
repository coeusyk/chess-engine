"""What went wrong in the played endgames: the online tablebase, the time, or an engine? Only the first two are a reason to start the part again.

    python3 outage.py RESULTS_JSONL [OUT.json]
    python3 outage.py check

Exit 0: the games have a verdict, and OUT.json says whether an engine failed in them. An illegal move of Vex is a verdict, whatever else is missing.
Exit 3: an answer of the tablebase or the time ran out, and no engine failed. The part may be started again.
Exit 4: an answer is missing and an engine failed without an explanation. The part is HELD, because a new start would lose that failure.

endgame_assessment.py calls all of this "unresolved" and ends with exit 0. An engine that crashed or stalled is "Unresolved: no bestmove" there, and an illegal move of Vex is
"Unresolved: illegal move by Vex". Here the second is a fault of correctness, and every failure that is not known to come from the tablebase or the clock is unexplained.
"""
import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

OUTAGE = re.compile(r"Unresolved: (request or time budget used up|time budget used up|tablebase status|tablebase request failed)")
HARMLESS = re.compile(r"Unresolved: (category |the outcome improved)")  # the tablebase answered, and its answer settles nothing. It would be the same again


def sort(records):
    out = {"missing": [], "faults": [], "unanswered": []}
    for r in records:
        for text in dict.fromkeys(filter(None, (r.get("error"), r["game"].get("ending")))):
            if OUTAGE.match(text):
                out["missing"].append(r["id"])
            elif "illegal move by Vex" in text:
                out["faults"].append(f"{r['id']}: {text}")
            elif re.match(r"(\w*Error|Unresolved|\w*Exception|\w*Expired):", text) and not HARMLESS.match(text):
                out["unanswered"].append(f"{r['id']}: {text}")
    return {"status": "fault" if out["faults"] else "unresolved" if out["unanswered"] else "pass", **out}


def main(results, out=None):
    rows = [json.loads(x) for x in Path(results).read_text().splitlines()]
    assert rows, "no endgame was played"
    found = sort(rows)
    if out:
        Path(out).write_text(json.dumps(found, indent=1) + "\n")
    print(f"{len(rows)} endgames, without an answer: {found['missing'] or 'none'}, failures of an engine: {found['faults'] + found['unanswered'] or 'none'}")
    return 0 if found["status"] == "fault" or not found["missing"] else 3 if found["status"] == "pass" else 4


def check():
    row = lambda i, ending=None, error=None: {"id": i, "game": {"ending": ending}} | ({"error": error} if error else {})  # noqa: E731
    for text in ("Unresolved: tablebase request failed", "Unresolved: tablebase status 404", "Unresolved: request or time budget used up", "Unresolved: time budget used up"):
        assert sort([row("a", text)]) == sort([row("a", None, text)]) == {"status": "pass", "missing": ["a"], "faults": [], "unanswered": []}, text
    for text in ("Unresolved: no bestmove", "RuntimeError: the engine ended", "BrokenPipeError: [Errno 32] Broken pipe", "KeyError: 'x'"):
        assert sort([row("a", text)])["status"] == "unresolved" and not sort([row("a", text)])["missing"], text
    assert sort([row("a", "Unresolved: illegal move by Vex: e2e5")])["status"] == "fault"
    for text in ("checkmate", "threefold repetition", "lost for Vex when the tablebase was reached", "Unresolved: category cursed-win", None):
        assert sort([row("a", text)]) == {"status": "pass", "missing": [], "faults": [], "unanswered": []}, text
    down, gone, illegal = (row(i, f"Unresolved: {t}") for i, t in (("a", "tablebase request failed"), ("b", "no bestmove"), ("c", "illegal move by Vex: e2e5")))
    with tempfile.TemporaryDirectory() as folder:
        file, out = Path(folder) / "results.jsonl", Path(folder) / "out.json"
        for rows, code, status in (([row("x", "checkmate")], 0, "pass"), ([down], 3, "pass"), ([gone], 0, "unresolved"), ([down, gone], 4, "unresolved"), ([illegal], 0, "fault"),
                                   ([down, illegal], 0, "fault"), ([down, gone, illegal], 0, "fault")):
            file.write_text("".join(json.dumps(r) + "\n" for r in rows))
            with contextlib.redirect_stdout(io.StringIO()):
                assert main(file, out) == code, rows
            assert json.loads(out.read_text())["status"] == status, rows
    # The messages above are those of the tool. A new one in it has to be sorted here first.
    tool = (Path(__file__).resolve().parents[4] / "tools" / "endgame_assessment.py").read_text()
    assert set(re.findall(r'raise Unresolved\(f?"([^"{]*)', tool)) == {"request or time budget used up", "tablebase status ", "tablebase request failed", "time budget used up", "no bestmove", "category ",
                                                                       "illegal move by Vex: ", "the outcome improved by a move of the side to move"}
    print("known answers ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    elif len(sys.argv) in (2, 3):
        raise SystemExit(main(*sys.argv[1:]))
    else:
        raise SystemExit(__doc__)
