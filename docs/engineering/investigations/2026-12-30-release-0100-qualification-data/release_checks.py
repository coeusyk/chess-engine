"""Verdicts of the checks before the matches, by section 3 of docs/releases/v0.10.0-readiness.md, with v0.9.0 (old) as the reference.

    python release_checks.py short-mates NEW_TACTICS.jsonl NEW_RESEARCH.jsonl SEVERITY.json
    python release_checks.py threads NEW_THREADS.jsonl
    python release_checks.py endgames OLD/summary.json NEW/summary.json
    python release_checks.py clock CLASSICAL.jsonl NETWORK.jsonl
    python release_checks.py check                                    known answers

Prints JSON and ends with status 1 when the check is not passed. The readings are those of analyze_stage1.py of 2026-12-23, which compared a network
with Classical. Its endgame rule takes the reference first, so v0.9.0 takes the place of Classical there. The screen of verified mating moves is not
here: tools/mate_moves.py gives its verdict.
"""
import json
import sys
from pathlib import Path

STAGE1 = Path(__file__).resolve().parents[1] / "2026-12-23-h512-s8a-production-qualification-data"
sys.path.insert(0, str(STAGE1))
import analyze_stage1 as stage1  # noqa: E402

ACCEPTED = {"mates-60", "src-3"}  # accepted by the owner for Empyrean I


def short_mates(tactics, research, severity):
    result = stage1.tactics(stage1.read(tactics), stage1.read(research), STAGE1 / "reachability.tsv", json.loads(Path(severity).read_text()))
    severe = {"-".join(i.split("-")[:2]) for i in result["severe"]}
    return {"severe": sorted(severe), "beyond_the_accepted": sorted(severe - ACCEPTED), "correctness": result["correctness"], "pass": severe <= ACCEPTED}


def endgames(old, new):
    r = stage1.endgames(old, new)
    return {"old": r["classical"], "new": r["network"], "new_first_move": r["network_first_move"], "fewer_than_old": r["fewer_than_classical"],
            "larger_positions": {"old": r["larger_positions"]["classical"], "new": r["larger_positions"]["network"]}, "pass": r["pass"]}


def clock(*files):
    rows = [json.loads(line) for f in files for line in Path(f).read_text(encoding="utf-8").splitlines()]
    flags = [r["game"] for r in rows if r["end"] == "flag"]
    return {"games": len(rows), "out_of_time": len(flags), "beyond_150_moves": sum(r["moves"] > 150 for r in rows), "pass": len(rows) == 24 * len(files) and not flags}


def check():
    import tempfile
    assert stage1.check(STAGE1 / "reachability.tsv") == "known answers ok"
    with tempfile.TemporaryDirectory() as folder:
        def games(name, count, end):
            path = Path(folder) / name
            path.write_text("".join(json.dumps({"game": i, "end": end if i == 0 else "over", "moves": 160}) + "\n" for i in range(count)))
            return path
        good, short, late = games("a", 24, "over"), games("b", 23, "over"), games("c", 24, "flag")
        assert clock(good, good)["pass"] and not clock(good, short)["pass"] and not clock(good, late)["pass"]

        def summary(name, wins, first="correct"):
            path = Path(folder) / name
            path.write_text(json.dumps({"win": {"completed win": wins}, "draw": {"completed draw": 6}, "first_move": {first: 9}, "first_move_deep": {"correct": 9},
                                        "without_verified_outcome": 0, "larger positions": {}, "tablebase": {"requests": 1}}))
            return path
        old = summary("old", 8)
        assert endgames(old, summary("n1", 7))["pass"] and not endgames(old, summary("n2", 6))["pass"] and not endgames(old, summary("n3", 8, "lost"))["pass"]
    return {"known answers": "ok", "pass": True}


if __name__ == "__main__":
    what, *args = sys.argv[1:] or [""]
    parts = {"short-mates": short_mates, "threads": stage1.threads, "endgames": endgames, "clock": clock, "check": check}
    if what not in parts:
        raise SystemExit(__doc__)
    answer = parts[what](*args)
    print(json.dumps(answer, indent=1))
    sys.exit(0 if answer["pass"] else 1)
