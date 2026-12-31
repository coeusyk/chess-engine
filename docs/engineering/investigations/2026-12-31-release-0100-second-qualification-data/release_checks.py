"""Verdicts of the checks before the matches, by section 3 of docs/releases/v0.10.0-readiness-2.md, with v0.9.0 (old) as the reference.

    python release_checks.py search-again TACTICS_DIR NETWORK BUDGET   searches what the screen lists again at 10,000,000 nodes, on both builds
    python release_checks.py short-mates TACTICS_DIR STOCKFISH BUDGET
    python release_checks.py threads NEW_THREADS.jsonl
    python release_checks.py endgames OLD_DIR NEW_DIR
    python release_checks.py clock CLASSICAL.jsonl NETWORK.jsonl
    python release_checks.py check                                    known answers

The tactical commands run in the folder that holds old.jar and new.jar. Exit status: 0 passed, 1 not passed, 3 open: something has to be resolved or
explained first. The readings of the threads and of the endgames are those of analyze_stage1.py of 2026-12-23, which compared a network with Classical. Its endgame rule takes the
reference first, so v0.9.0 takes the place of Classical there. The screen of verified mating moves has its own verdict, from tools/mate_moves.py.

Two lists are searched again:
  production   mates in 3 or less that new reports with Classical and not with Empyrean I (the inherited gate on short mates)
  comparison   mates in 3 or less that old has and new has not, and the lost positions of a significant net loss, for each evaluator
Whether a move keeps the mate is decided by a proof on the move generator of old.jar that python-chess checks, never by a score. A production move with a proved
mate is no severe miss. One without it is severe when Stockfish says that the win is gone, and open when it says that the move still wins, because that is an
opinion: a larger BUDGET or the owner settles it. The comparison list passes when TACTICS_DIR/explained.txt has a line
EVALUATOR POSITION REASON for every entry of it, for example "nnue mates-60 REASON".
"""
import contextlib
import io
import json
import re
import sys
from pathlib import Path

STAGE1 = Path(__file__).resolve().parents[1] / "2026-12-23-h512-s8a-production-qualification-data"
sys.path[:0] = [str(STAGE1), str(STAGE1.parents[3] / "tools")]
import analyze_stage1 as stage1  # noqa: E402
import mate_moves  # noqa: E402

ACCEPTED = {"mates-60", "src-3"}  # accepted by the owner for Empyrean I
AGAIN = 10_000_000


def short(i):
    return "-".join(i.split("-")[:2])  # "mates-60-row1144629" is mates-60


def rows_of(folder, suffix=""):
    return {name: mate_moves.load_rows(folder / f"{side}{suffix}.jsonl") for name, side in (("reference", "old"), ("candidate", "new"))}


def prover(folder, budget):
    return mate_moves.Prover(Path("old.jar"), int(budget), folder / "verdicts.jsonl").ask


def lists(sides, ask):
    """(production, comparison) as sets of (evaluator, id)."""
    new, kinds = sides["candidate"], stage1.classes(STAGE1 / "reachability.tsv")
    for name, rows in sides.items():
        assert set(rows) == {(e, i) for e in ("classical", "nnue") for i in kinds}, f"{name}: not the registered 1,070 positions with both evaluators"
        assert {r.get("nodes_limit") for r in rows.values()} == {1_000_000}, f"{name}: not searched at 1,000,000 nodes"
    production = {("nnue", i) for e, i in new if e == "classical" and kinds[i] == "blocking" and (new[e, i].get("mate") or 9) <= mate_moves.SHORT_MATE
                  and stage1.found(new[e, i]) and not stage1.found(new["nnue", i])}
    comparison = set()
    for e, part in mate_moves.compare(sides, ask)["evaluators"].items():
        comparison |= {(e, i) for i in part["short"] + (part["primary"]["lost"] if part["primary"]["verdict"] == "SIGNIFICANT NET LOSS" else [])}
    return production, comparison


def search_again(folder, network, budget):
    folder, step1 = Path(folder), stage1.prepare.harness()
    sides = rows_of(folder)
    production, comparison = lists(sides, prover(folder, budget))
    (folder / "again.json").write_text(json.dumps({"production": sorted(production), "comparison": sorted(comparison)}, indent=1) + "\n")
    for name, side in (("reference", "old"), ("candidate", "new")):
        file = folder / f"{side}-again.jsonl"
        done = set(mate_moves.load_rows(file)) if file.exists() and file.stat().st_size else set()
        with open(file, "a", encoding="utf-8") as f:
            for e in ("classical", "nnue"):
                todo = sorted(i for k, i in (production | comparison) - done if k == e)
                engine = step1.Engine(f"{side}.jar", network if e == "nnue" else None) if todo else None
                for i in todo:
                    row = sides[name][e, i]
                    engine.send("ucinewgame")
                    f.write(json.dumps({"id": i, "fen": row["fen"], "mate": row["mate"], "eval": e, "nodes_limit": AGAIN,
                                        **engine.search(row["fen"], None, f"go nodes {AGAIN} movetime 120000", 180)}) + "\n")
                if engine:
                    engine.close()
    return {"production": len(production), "comparison": len(comparison), "pass": True}


def gate(production, comparison, result, explained):
    """The verdict from the comparison of the searches at 10,000,000 nodes."""
    found = {k: result["evaluators"][k[0]]["results"]["candidate"][k[1]] for k in production}
    kept = {short(i) for (_, i), (_, proof, _) in found.items() if proof and proof.proved}
    severe = {short(i) for (_, i), (kind, _, score) in found.items() if short(i) not in kept and (kind == "illegal" or score and not score.winning())} - ACCEPTED
    unproved = {short(i) for _, i in found} - kept - severe - ACCEPTED
    not_explained = sorted(f"{e} {short(i)}" for e, i in comparison if f"{e} {short(i)}" not in explained)
    status = mate_moves.status(result)
    out = {"production": {short(i): mate_moves.describe(x) for (_, i), x in sorted(found.items())}, "severe": sorted(severe), "mate_not_proved": sorted(unproved),
           "explain_before_match_a": not_explained, "false_or_unresolved_reports": status}
    out["open"] = bool(unproved or not_explained or status == 3)
    return out | {"pass": not severe and not status and not out["open"], "failed": bool(severe or status in (1, 2))}


def explanations(text):
    """{"nnue mates-60"} for every line EVALUATOR POSITION REASON."""
    return {f"{m[1]} {m[2]}" for m in re.finditer(r"^(classical|nnue)[ \t]+([\w-]+)[ \t]+\S", text, re.M)}


def searched(sides, first, wanted):
    """All rows, also of entries that a larger budget has taken off the lists: a false report found there stays a false report. Before that a check that
    every entry was searched on both builds from the position of the screen."""
    for name, rows in sides.items():
        assert wanted <= set(rows), f"{name}: not searched again: {sorted(wanted - set(rows))}"
        assert all(r["nodes_limit"] == AGAIN and r["fen"] == first[name][k]["fen"] for k, r in rows.items()), f"{name}: another position or node limit"
    return sides


def short_mates(folder, stockfish, budget):
    folder = Path(folder)
    listed = json.loads((folder / "again.json").read_text())
    production, comparison = ({tuple(k) for k in listed[name]} for name in ("production", "comparison"))
    if not production | comparison and not any((folder / f"{side}-again.jsonl").stat().st_size for side in ("old", "new")):
        return {"searched_again": 0, "pass": True}
    judge = mate_moves.Judge(Path(stockfish))
    try:
        result = mate_moves.compare(searched(rows_of(folder, "-again"), rows_of(folder), production | comparison), prover(folder, budget), judge)
    finally:
        judge.close()
    mate_moves.show(result, judge.identity)
    notes = folder / "explained.txt"
    return gate(production, comparison, result, explanations(notes.read_text(encoding="utf-8")) if notes.exists() else set())


def endgames(old, new):
    """The pass rule of 2026-12-23, and before it: both sides measured every position with a verified outcome. A game that a tablebase request, a timeout or an engine
    error ended is no result of either side, so the comparison stays open."""
    records = [{r["id"]: r for r in map(json.loads, (Path(d) / "results.jsonl").read_text(encoding="ascii").splitlines())} for d in (old, new)]
    start = [{i: r.get("reference", {}).get("outcome") for i, r in side.items() if r["tablebase_size"]} for side in records]
    not_measured = [f"{name} {i}: {r.get('error') or r['game'].get('ending')}" for name, side in zip(("old", "new"), records) for i, r in side.items()
                    if "error" in r or re.match(r"\w+: ", r["game"].get("ending") or "")  # "Unresolved: ...", "TimeoutError: ...", on every position
                    or r["tablebase_size"] and r["game"]["result"] == "unresolved" and r["reference"].get("outcome") != "loss"]
    same = set(records[0]) == set(records[1]) and len(records[0]) == 20 and start[0] == start[1]
    r = stage1.endgames(Path(old) / "summary.json", Path(new) / "summary.json")
    open_ = bool(not_measured) or not same
    return {"old": r["classical"], "new": r["network"], "new_first_move": r["network_first_move"], "fewer_than_old": r["fewer_than_classical"],
            "larger_positions": {"old": r["larger_positions"]["classical"], "new": r["larger_positions"]["network"]},
            "same_positions": same, "not_measured": not_measured, "open": open_, "pass": r["pass"] and not open_}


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

        def played(name, wins, first="correct", ending=None, positions=20, broken=0):
            path = Path(folder) / name
            path.mkdir()
            path.joinpath("summary.json").write_text(json.dumps({"win": {"completed win": wins}, "draw": {"completed draw": 6}, "first_move": {first: 9},
                                                                 "first_move_deep": {"correct": 9}, "without_verified_outcome": 0, "larger positions": {}, "tablebase": {"requests": 1}}))
            rows = [{"id": i, "tablebase_size": i < 14, "reference": {"outcome": "win"}, "game": {"result": "completed win", "ending": "checkmate"}} for i in range(positions)]
            if ending:
                rows[broken]["game"] = {"result": "unresolved", "ending": ending}
            path.joinpath("results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            return path
        old = played("old", 8)
        assert endgames(old, played("n1", 7))["pass"] and not endgames(old, played("n2", 6))["pass"] and not endgames(old, played("n3", 8, "lost"))["pass"]
        broken = played("o2", 7, ending="Unresolved: tablebase request failed")
        assert endgames(broken, old)["open"] and not endgames(broken, old)["pass"] and endgames(old, broken)["open"] and endgames(old, played("n4", 8, positions=19))["open"]
        assert endgames(old, played("n5", 8, ending="RuntimeError: timeout", broken=18))["open"]                       # a larger position, stopped by an error
        assert endgames(old, played("n6", 8, ending="lost for Vex when the tablebase was reached", broken=18))["pass"]  # a larger position, played to its end
    # What a search again can show. Verdict is (shortest proved mate or 0, refuted up to).
    proved, refuted, ran_out = mate_moves.Verdict(5, 4), mate_moves.Verdict(0, 7), mate_moves.Verdict(0, 3)
    said = lambda value: mate_moves.Score("mate", value)  # noqa: E731

    def one(kind, proof, score, name="mates-7-row1", listed=("production",), explained=(), findings=(), unresolved=()):
        key = {("nnue", name)}
        result = {"findings": {"candidate": list(findings)}, "unresolved": {"candidate": list(unresolved)},
                  "evaluators": {"nnue": {"primary": {"verdict": ""}, "results": {"candidate": {name: (kind, proof, score)}}}}}
        g = gate(key if "production" in listed else set(), key if "comparison" in listed else set(), result, set(explained))
        return "pass" if g["pass"] else "failed" if g["failed"] else "open"
    assert one("longer", proved, None) == "pass"                                    # a longer mate, proved
    assert one("winning", refuted, said(9)) == "open"                               # Stockfish announces a mate that nothing proves
    assert one("not_winning", refuted, said(-3)) == "failed"                        # the win is gone
    assert one("unresolved_longer", ran_out, said(9)) == "open" and one("unresolved_longer", ran_out, mate_moves.Score("cp", 0)) == "failed"
    assert one("not_winning", refuted, said(-3), name="mates-60-row1144629") == "pass"  # accepted by the owner
    assert one("shortest", proved, None, findings=["false report"]) == "failed"     # a mate that new only claims to have found again
    assert one("shortest", proved, None, unresolved=["report"]) == "open"
    assert one("shortest", proved, None, listed=("comparison",)) == "open" and one("shortest", proved, None, listed=("comparison",), explained=["nnue mates-7"]) == "pass"
    assert one("shortest", proved, None, listed=("comparison",), explained=["classical mates-7"]) == "open"
    assert explanations("nnue mates-7 found again\nclassical mates-7\nmates-8 nnue x\n") == {"nnue mates-7"}
    again = {"reference": {("nnue", "a"): {"fen": "f", "nodes_limit": AGAIN}}, "candidate": {}}
    for wanted, fen, works in (({("nnue", "a")}, "f", False), (set(), "f", True)):
        try:
            searched(again, {"reference": {("nnue", "a"): {"fen": fen}}, "candidate": {}}, wanted)
            assert works
        except AssertionError as error:
            assert not works and "not searched again" in str(error)
    # A false mate report at 10,000,000 nodes still fails after a larger budget has taken its position off the lists.
    global prover
    real, prover = (prover, mate_moves.Judge), lambda folder, budget: lambda queries: {q: mate_moves.Verdict(0, q.bound) for q in queries}
    mate_moves.Judge = type("NoJudge", (), {"identity": "none", "__init__": lambda self, path: None, "close": lambda self: None,
                                            "__call__": lambda self, *move: mate_moves.Score("cp", 900)})
    try:
        for value, passes in ((2, False), (None, True)):
            with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
                row = {"id": "mates-7-row1", "eval": "nnue", "fen": "7k/8/5K2/6Q1/8/8/8/8 w - - 0 1", "mate": 1, "bestmove": "g5g1", "pv": ["g5g1"], "kind": "cp", "value": 900}
                for side in ("old", "new"):
                    Path(folder, f"{side}.jsonl").write_text(json.dumps(row | {"nodes_limit": 1_000_000}) + "\n")
                    claim = {"kind": "mate", "value": value} if side == "new" and value else {}
                    Path(folder, f"{side}-again.jsonl").write_text(json.dumps(row | claim | {"nodes_limit": AGAIN}) + "\n")
                Path(folder, "again.json").write_text('{"production": [], "comparison": []}')
                assert short_mates(folder, "", 1)["pass"] == passes
    finally:
        prover, mate_moves.Judge = real
    return {"known answers": "ok", "pass": True}


if __name__ == "__main__":
    what, *args = sys.argv[1:] or [""]
    parts = {"search-again": search_again, "short-mates": short_mates, "threads": stage1.threads, "endgames": endgames, "clock": clock, "check": check}
    if what not in parts:
        raise SystemExit(__doc__)
    answer = parts[what](*args)
    print(json.dumps(answer, indent=1))
    sys.exit(0 if answer["pass"] else 3 if answer.get("open") and not answer.get("failed") else 1)
